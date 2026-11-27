// @vitest-environment jsdom
// Trading Lab > Order Flow > Global, the world's largest companies beside the US 500 (backend lab/world_flow.py): a region filter (All, US, Europe,
// Asia-Pacific, Middle East, Canada) that every Global view keeps, each market's own session (a closed market shows its last session, labelled),
// tiles named and priced in the company's own currency, hover cards with market value and value traded in US dollars, and the phone layout.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { inr, setFlowMarket, setFlowScope, universe, usdShort } from "../lib/flow";
import { barEvery } from "../lib/flowmap";

const auth = { ready: true, user: { id: "u1", email: "m@example.com", role: "admin" } as unknown, features: ["trading_lab"] as string[] };
vi.mock("../lib/auth", () => ({ useAuth: () => auth }));
import { OrderFlowPage } from "./OrderFlow";

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const sess = (code: string, city: string, state: "open" | "closed" | "break", date: string, region: string) => ({
  code, exchange: `${city} exchange`, city, state, reason: state === "closed" ? "after the close" : state === "break" ? "lunch break" : null, sessionDate: date,
  label: state === "open" ? `${city} open` : state === "break" ? `${city} lunch break` : `${city} closed · last session ${date === "2026-11-26" ? "Thu 26 Nov" : "Fri 27 Nov"}`,
  hours: "09:00–15:30 local time (05:30–12:00 IST)", region,
});
const row = (symbol: string, name: string, changePct: number, sector: string, region: string, cur: string, price: number, s: ReturnType<typeof sess>, extra = {}) => ({
  symbol, name, sector, industry: null, lot: null, price, previousClose: +(price / (1 + changePct / 100)).toFixed(2), change: +(price - price / (1 + changePct / 100)).toFixed(2), changePct,
  open: null, high: null, low: null, volume: 2_000_000, vwap: null, vwapGapPct: null, oi: null, oiChange: null, oiChangePct: null, buildup: null,
  direction: changePct > 0 ? 1 : -1, pivots: null, pivotsFrom: null, zone: null, agreement: { score: 0, of: 0, facts: {} }, asOf: null, notes: [],
  region, country: "Japan", exchange: s.code, exchangeName: s.exchange, currency: cur, marketCap: 250e9, fxUsd: cur === "USD" ? 1 : 0.00644, fxAsOf: "2026-11-27T08:31+05:30",
  turnoverUsd: 94e6, shares: 11.8e9, sharesAsOf: "2026-09-30", session: s, ...extra,
});
const TOKYO = sess("TSE", "Tokyo", "break", "2026-11-27", "asia"), HK = sess("HKEX", "Hong Kong", "open", "2026-11-27", "asia");
const LONDON = sess("LSE", "London", "closed", "2026-11-26", "europe"), CPH = sess("CPH", "Copenhagen", "closed", "2026-11-26", "europe");
const RIYADH = sess("TADAWUL", "Riyadh", "closed", "2026-11-26", "me"), NY = sess("US", "New York", "closed", "2026-11-25", "us");
const STOCKS = [
  row("7203.T", "Toyota Motor", 0.59, "Consumer Discretionary", "asia", "JPY", 3397, TOKYO),
  row("0700.HK", "Tencent", 0.88, "Technology", "asia", "HKD", 344, HK, { country: "China" }),
  row("SHEL.L", "Shell", 1.91, "Energy", "europe", "GBP", 36.24, LONDON, { country: "United Kingdom", fxUsd: 1.3125 }),
  row("NOVO-B.CO", "Novo Nordisk", -1.08, "Health Care", "europe", "DKK", 277.25, CPH, { country: "Denmark", fxUsd: 0.155 }),
  row("2222.SR", "Saudi Aramco", -0.46, "Energy", "me", "SAR", 26.38, RIYADH, { country: "Saudi Arabia", fxUsd: 0.2667 }),
  row("AAPL", "Apple Inc.", 1.2, "Technology", "us", "USD", 101.2, NY, { exchange: "US", country: undefined, turnoverUsd: undefined }),
];
const times = ["05:35", "05:40", "07:00", "07:05", "13:30", "13:35", "20:00", "20:05"];
const LINES = { times, change: { "7203.T": [0.2, 0.59, null, null, null, null, null, null], "0700.HK": [null, null, 0.4, 0.88, null, null, null, null],
  "SHEL.L": [null, null, null, null, 0.6, 1.91, null, null], "NOVO-B.CO": [null, null, null, null, -0.5, -1.08, null, null], "2222.SR": [null, null, null, null, -0.2, -0.46, null, null],
  AAPL: [null, null, null, null, null, null, 0.5, 1.2] } };
const MARKETS = [TOKYO, HK, RIYADH, LONDON, CPH, NY].map((m) => ({ ...m, companies: 1 }));
const sectors = [...new Set(STOCKS.map((s) => s.sector))].map((sector) => {
  const g = STOCKS.filter((s) => s.sector === sector);
  return { sector, stocks: g.length, up: g.filter((s) => s.changePct > 0).length, down: g.filter((s) => s.changePct < 0).length,
    avgChangePct: +(g.reduce((a, s) => a + s.changePct, 0) / g.length).toFixed(2), buildups: {}, oiChange: null, symbols: g.map((s) => s.symbol) };
});
const snap = (region: string, stocks = STOCKS, markets = MARKETS) => ({
  ready: true, market: "world", currency: "USD", region, regions: { all: 6, us: 1, europe: 2, asia: 2, me: 1, americas: 0 }, tradeDay: "2026-11-25",
  takenAt: "2026-11-27T08:30:00+05:30", live: markets.some((m) => m.state === "open"), markets,
  notes: ["Outside the US: each company at its home exchange from Yahoo Finance's public chart data."],
  summary: { stocks: stocks.length, up: stocks.filter((s) => s.changePct > 0).length, down: stocks.filter((s) => s.changePct < 0).length, flat: 0, medianChangePct: 0.59,
    buildups: { long_buildup: 0, short_buildup: 0, short_covering: 0, long_unwinding: 0 }, distribution: [{ from: -2, to: -1, count: 1 }, { from: 0, to: 0.5, count: 0 }, { from: 0.5, to: 1, count: 2 }, { from: 1, to: 2, count: 2 }],
    sectors: sectors.filter((x) => stocks.some((s) => s.sector === x.sector)) },
  stocks, lines: LINES,
});
const MONEY = { ready: true, market: "world", currency: "USD", unit: "US$ million", region: "europe", tradeDay: "2026-11-26", takenAt: "2026-11-27T08:30:00+05:30",
  in: 12.4, out: 8.1, net: 4.3, stepMinutes: 5, steps: 100, latest: "22:00", surge: null, markets: [LONDON, CPH], notes: [],
  stocks: [{ symbol: "SHEL.L", sector: "Energy", in: 12.4, out: 2, net: 10.4, surge: 0, market: "London", open: false },
    { symbol: "NOVO-B.CO", sector: "Health Care", in: 0, out: 6.1, net: -6.1, surge: 0, market: "Copenhagen", open: false }],
  sectors: [{ sector: "Energy", in: 12.4, out: 2, net: 10.4, surge: 0, stocks: [{ symbol: "SHEL.L", sector: "Energy", in: 12.4, out: 2, net: 10.4, surge: 0, market: "London", open: false }] },
    { sector: "Health Care", in: 0, out: 6.1, net: -6.1, surge: 0, stocks: [{ symbol: "NOVO-B.CO", sector: "Health Care", in: 0, out: 6.1, net: -6.1, surge: 0, market: "Copenhagen", open: false }] }] };

const urls: string[] = [];
let phone = false;
beforeEach(() => {
  urls.length = 0; phone = false;
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: phone && /max-width/.test(q), media: q, addEventListener: () => {}, removeEventListener: () => {}, addListener: () => {}, removeListener: () => {} }));
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    const url = String(u); urls.push(url);
    if (url.includes("/api/lab/access")) return json({ access: true, reason: "admin", expiresAt: null, signals: false });
    if (url.includes("/api/lab/flow/global/money")) return json(MONEY);
    if (url.includes("/api/lab/flow/global")) {
      const r = new URL(url, "http://x").searchParams.get("r") ?? new URL(url, "http://x").searchParams.get("region") ?? "all";
      return json(r === "europe" ? snap("europe", STOCKS.filter((s) => s.region === "europe"), [LONDON, CPH].map((m) => ({ ...m, companies: 1 }))) : snap(r));
    }
    return json({ ready: false, reason: "Not yet." });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); setFlowMarket("india"); setFlowScope("us"); });
const wrap = (path: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><OrderFlowPage /></MemoryRouter></QueryClientProvider>);
const settle = async () => { for (let i = 0; i < 5; i++) await act(async () => { await new Promise((r) => setTimeout(r, 20)); }); };
const point = (el: Element) => { const e = new MouseEvent("pointermove", { bubbles: true, clientX: 100, clientY: 100 }); Object.defineProperty(e, "pointerType", { value: "mouse" }); return fireEvent(el, e); };
const pop = () => screen.getByRole("tooltip");
const BANNED = /\b(buy|sell|hold|target|best|top pick|recommended|forecast|likely|will rise|will fall|bullish|bearish|signal)s?\b/i;

describe("Global, the region filter", () => {
  it("All by default with each region's count; choosing Europe reads only Europe and every Global view keeps it", async () => {
    wrap("/lab/flow?m=global"); await settle();
    const group = screen.getByRole("group", { name: "Region" });
    const names = within(group).getAllByRole("link").map((a) => a.getAttribute("aria-label"));
    expect(names).toEqual(["All: 6 companies", "US: 1 companies", "Europe: 2 companies", "Asia-Pacific: 2 companies", "Middle East: 1 companies", "Canada: 0 companies"]);
    expect(within(group).getByRole("link", { name: /^All/ }).getAttribute("aria-pressed")).toBe("true");
    expect(urls.some((u) => u.endsWith("/api/lab/flow/global"))).toBe(true);
    const europe = within(group).getByRole("link", { name: /^Europe/ });
    expect(europe.getAttribute("href")).toBe("/lab/flow?m=global&r=europe");
    fireEvent.click(europe); await settle();
    expect(urls.some((u) => u.endsWith("/api/lab/flow/global?region=europe"))).toBe(true);
    expect(within(screen.getByRole("group", { name: "Region" })).getByRole("link", { name: /^Europe/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("link", { name: "Flow board" }).getAttribute("href")).toBe("/lab/flow?view=board&m=global&r=europe");
    expect(screen.getByRole("link", { name: "India" }).getAttribute("href")).toBe("/lab/flow");          // India has no region
  });
  it("pointing at a region says what it holds", async () => {
    wrap("/lab/flow?m=global"); await settle();
    point(within(screen.getByRole("group", { name: "Region" })).getByRole("link", { name: /^Middle East/ }));
    expect(pop().textContent).toContain("Sunday to Thursday");
  });
});

describe("Global, each market's own session", () => {
  it("lists every market with its state; a closed market shows the date of its last session", async () => {
    wrap("/lab/flow?m=global"); await settle();
    const strip = screen.getByRole("region", { name: "Markets and their sessions" });
    expect(strip.textContent).toContain("1 of 6 markets open now");
    const london = within(strip).getByLabelText("London closed · last session Thu 26 Nov, 1 companies");
    expect(london.className).toContain("closed"); expect(london.textContent).toContain("closed · Thu, 26 Nov");
    expect(within(strip).getByLabelText(/Tokyo lunch break/).textContent).toContain("lunch break");
    point(london);
    expect(within(pop()).getByText("Hours")).toBeTruthy(); expect(within(pop()).getByText("Last session")).toBeTruthy();
    expect(pop().textContent).toContain("Closed: its figures are from its last session");
    expect(screen.getByRole("status").textContent).toContain("Live · 1 of 6 markets open");
  });
  it("a long list shows 15 markets, then the rest on request", async () => {
    const many = Array.from({ length: 20 }, (_, i) => ({ ...sess(`X${i}`, `City ${i}`, "closed", "2026-11-26", "europe"), companies: 1 }));
    vi.stubGlobal("fetch", vi.fn(async (u: string) => (String(u).includes("/api/lab/access") ? json({ access: true, reason: "admin", expiresAt: null, signals: false }) : json(snap("all", STOCKS, many)))));
    wrap("/lab/flow?m=global"); await settle();
    const strip = screen.getByRole("region", { name: "Markets and their sessions" });
    expect(within(strip).getAllByRole("listitem")).toHaveLength(15);
    fireEvent.click(within(strip).getByRole("button", { name: "Show 5 more" }));
    expect(within(strip).getAllByRole("listitem")).toHaveLength(20);
    expect(screen.getByRole("status").textContent).toContain("Every market closed · last sessions");
  });
});

describe("Global, the world's companies on the board and in the cards", () => {
  it("tiles carry the company's name, its own currency and its market's session; a closed market's tile is dashed", async () => {
    wrap("/lab/flow?view=board&m=global"); await settle();
    const shell = screen.getByRole("img", { name: /^Shell \+1\.91%, SHEL\.L, London closed · last session Thu 26 Nov/ });
    expect(shell.getAttribute("class")).toContain("closed");
    const hk = screen.getByRole("img", { name: /^Tencent \+0\.88%, 0700\.HK, Hong Kong open/ });
    expect(hk.getAttribute("class")).not.toContain("closed");
    expect(screen.getByRole("link", { name: /^AAPL \+1\.20%, Apple Inc\./ })).toBeTruthy();     // a US share still links to its page
    expect(document.body.textContent).toContain("Dashed: the market is closed; the tile shows its last session");
    expect(document.body.textContent).toContain("£36.24");
    point(shell);
    const t = pop();
    for (const label of ["Market value", "Value traded", "Volume", "Previous close", "Exchange", "Session", "US$ rate"]) expect(within(t).getByText(label)).toBeTruthy();
    expect(t.textContent).toContain("$250.0 bn"); expect(t.textContent).toContain("$94 mn"); expect(t.textContent).toContain("1 GBP = $1.3125");
    expect(t.textContent).toContain("London closed · last session Thu 26 Nov"); expect(t.textContent).toContain("the market is closed: its last session");
  });
  it("Market depth's cards show the name, the session and the US$ figures, and the page speaks of companies", async () => {
    wrap("/lab/flow?m=global"); await settle();
    const card = screen.getByRole("article", { name: "Toyota Motor" });
    expect(card.textContent).toContain("¥3,397"); expect(card.textContent).toContain("Tokyo lunch break"); expect(card.textContent).toContain("Market value");
    expect(within(card).queryByRole("link")).toBeNull();                                         // no FinLit page for a Tokyo share
    point(card);
    expect(pop().textContent).toContain("1 JPY = $0.00644");
    expect(screen.getByRole("status").textContent).toContain("6 companies");
    expect(document.body.textContent).toContain("Outside the US: about a hundred of the largest companies");
  });
  it("Money Flow reads the chosen region and says when a market is closed", async () => {
    wrap("/lab/flow?view=money&m=global&r=europe"); await settle();
    expect(urls.some((u) => u.endsWith("/api/lab/flow/global/money?region=europe"))).toBe(true);
    const item = screen.getAllByRole("listitem").find((li) => li.textContent?.startsWith("SHEL.L"))!;
    point(item);
    expect(pop().textContent).toContain("London closed, last session"); expect(pop().textContent).toContain("net, last session");
    expect(document.body.textContent).toContain("Outside the US the steps are Yahoo Finance's 5-minute bars");
  });
  it("on a phone: the region filter, the market list and the board's phone layout, nothing advises", async () => {
    phone = true;
    wrap("/lab/flow?view=board&m=global"); await settle();
    expect(screen.getByRole("group", { name: "Region" })).toBeTruthy();
    expect(screen.getByRole("region", { name: "Markets and their sessions" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Direction" })).toBeTruthy();                        // the phone board
    document.querySelector(".pdisc")?.remove();                                                      // the site disclaimer names those words to rule them out
    expect((document.body.textContent ?? "").match(BANNED)).toBeNull();
  });
});

describe("Global, the words and the money", () => {
  it("prices in each company's own currency, US dollars in short, and the bar length from the step", () => {
    setFlowMarket("global");
    expect(inr(3397, "JPY")).toBe("¥3,397"); expect(inr(36.235, "GBP")).toBe("£36.24"); expect(inr(277.25, "DKK")).toMatch(/^DKK\s277\.25$/); expect(inr(101.2)).toBe("$101.20");
    expect(usdShort(4.42e12)).toBe("$4.42 tn"); expect(usdShort(182.4e9)).toBe("$182.4 bn"); expect(usdShort(null)).toBe("—");
    expect(universe()).toBe("US companies"); setFlowScope("world"); expect(universe()).toBe("companies");
    expect(barEvery(["20:00", "20:05", "20:10"])).toEqual({ every: 3, minutes: 15 }); expect(barEvery(["23:50", "00:00", "00:10"])).toEqual({ every: 2, minutes: 20 });
    setFlowMarket("india"); expect(inr(1234.5, "JPY")).toBe("₹1,234.50");
  });
});
