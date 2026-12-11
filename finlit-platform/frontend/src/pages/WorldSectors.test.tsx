// @vitest-environment jsdom
// Global Desk Part 17 (docs/WORLD.md D93-D96, task #642): sector heat from world events and the analog explorer (/world/sectors). The grid (rows in
// NSE's order under their macro sectors, columns in the library's order, a shaded link per linked cell to the desk filtered to it, the tooltip
// with the channel and the stories, a dot where no rule links, Sector Pulse's breadth or a dash with its reason, the legend, the 7-day window in
// the address), the table view, the analog explorer (the trigger, the horizons, "N too small" rows that keep N, the taxonomy's order, the GDELT
// coverage beside the episodes, the event studies), the Gold lock (no reading asked for) and the closed desk. The figures here are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SectorAccess } from "../lib/sectorAccess";
import { UIProvider } from "../lib/ui";
import { SECTORS_HEAD, WorldSectorsPage } from "./WorldSectors";
import { LOCK_POINTS, NOT_A_FORECAST, PAGE_LINE, analogRows, moveText, pct, type AnalogRow, type SectorHeat } from "../lib/worldSectors";

const RULE = { channel: "Input cost", mechanism: "Input cost", channelLine: "What a business pays for raw materials, fuel and power.", level: "Basic industry", target: "Paints",
  line: "When crude oil prices rise, companies in Paints tend to pay more for raw materials.", strength: "strong", strengthLabel: "Direct link" };
const STORY = { id: 41, title: "Brent crude jumps 4% as OPEC+ extends output cuts", outlet: "Example Times", outlets: 6, lastSeen: "2026-12-10T04:00:00Z", lastSeenText: "09:30 IST",
  importance: 72, level: "High", match: 0.9, href: "/world/story/41" };
const linked = (driver: string, sector: string, intensity: number, step: number) => ({ driver, linked: true as const, intensity, step,
  coverage: { part: intensity - 30 > 0 ? intensity - 30 : intensity, stories: 1, named: 1, weight: 0.81, link: 1 },
  factor: { part: intensity > 30 ? 30 : 0, weight: 1, why: "Moved together with this series over 240 sessions in FinLit's factor statistics (t 3.1): counted in full.", beta: null },
  rules: [RULE], moreRules: 0, storyIds: [41], deskHref: `/world?tagged=${driver}&reach=${sector}&hours=24` });
const none = (driver: string) => ({ driver, linked: false as const, intensity: null, step: null, why: "No channel rule in the driver library links this driver to this sector." });
const HEAT = (window: "24h" | "7d"): SectorHeat => ({
  window, windowLabel: window === "24h" ? "Last 24 hours" : "Last 7 days", windows: [{ id: "24h", label: "Last 24 hours" }, { id: "7d", label: "Last 7 days" }],
  asOf: "2026-12-10T06:00:00Z", asOfIst: "10 Dec 2026, 11:30", title: "Sector heat from world events", label: "Exposure map, not a forecast",
  line: "How much each driver is in the news and how far its market series moved. It describes attention and movement, not which way a sector goes.",
  legend: ["Intensity runs from 0 to 100.", "A darker cell means more coverage and a larger move, not good or bad news: intensity has no direction."],
  method: ["Rows: NSE's 22 sectors in NSE's own order."], disclaimer: "It is not a recommendation. Information only, not investment advice.",
  reverseNote: "The same channels tend to work the other way when the driver moves the other way.", breadthLabel: "Stocks rising (Sector Pulse)",
  breadthLine: "Of every 100 counted stocks in the sector, how many are above their 20-day average.",
  steps: [1, 2, 3, 4, 5].map((s) => ({ step: s, from: (s - 1) * 20, to: s * 20 })),
  columns: [
    { code: "crude-oil", name: "Crude oil", family: "Energy", move: "When crude oil prices rise", href: "/world/drivers/crude-oil", stories: window === "24h" ? 1 : 3, sectorsReached: 2,
      factor: { label: "Brent crude (spot)", unit: "per cent", source: "test", move: 6, usual: 2, size: 3, from: "2026-12-08", to: "2026-12-09", fresh: true, why: null, factor: "brent" },
      topStories: [STORY], active: "stories" },
    { code: "gold", name: "Gold", family: "Commodities", move: "When the gold price rises", href: "/world/drivers/gold", stories: 1, sectorsReached: 1, factor: null, topStories: [], active: "stories" },
  ],
  rows: [
    { code: "IN0101", name: "Chemicals", macro: "Commodities", macroCode: "IN01", factorSector: null, breadth: { value: null, why: "Sector Pulse has no group for this sector in its current data set." },
      cells: [none("crude-oil"), none("gold")] },
    { code: "IN0202", name: "Consumer Durables", macro: "Consumer Discretionary", macroCode: "IN02", factorSector: { code: "paints", name: "Paints", share: 0.4 },
      breadth: { value: 61.3, counted: 40, date: "2026-12-09", href: "/sectors/consumer-durables?show=sectors", why: null }, cells: [linked("crude-oil", "IN0202", 69, 4), none("gold")] },
    { code: "IN0501", name: "Financial Services", macro: "Financial Services", macroCode: "IN05", factorSector: null,
      breadth: { value: null, why: "Sector Pulse gives no reading for this sector: only 5 stocks are counted in it, too few for one.", note: "Only 5 stocks" }, cells: [none("crude-oil"), linked("gold", "IN0501", 12, 1)] },
  ],
  stories: { 41: STORY }, counts: { drivers: 2, sectors: 3, cells: 2, stories: 1 }, empty: null, breadthWhy: null, breadthDate: "2026-12-09", factorSnapshot: null,
});
const arow = (entity: string, name: string, order: number, horizon: number, o: Partial<AnalogRow> = {}): AnalogRow => ({ trigger: "brent_up_5pct_week", entityType: "sector", entity, name,
  horizon, status: "ok", n: 12, nNeeded: 8, median: 0.42, q1: -0.8, q3: 1.3, iqr: 2.1, hitRate: 0.58, sampleStart: "2008-03-01", sampleEnd: "2026-10-01",
  line: `In 12 episodes ... ${name}`, order, ...o });
const ANALOGS = {
  caption: "Past co-movement, not a forecast. Computed by FinLit.", disclaimer: "These figures describe what each sector did against the Nifty 500. Information only, not investment advice.",
  method: ["An episode: the series' move over a week passed the threshold."], horizons: [1, 5, 20], minN: 8,
  snapshot: { snapshotId: "a1b2c3", asOf: "2026-12-05", computedAt: null },
  triggers: [
    { key: "brent_up_5pct_week", label: "Brent up 5% in a week", rule: "Brent crude rose 5% or more in a week", series: "Brent crude (spot)", source: "EIA", publicationLagDays: 1,
      seriesFirst: "1990-01-01", seriesLast: "2026-12-04", unit: "per cent", spanDays: 7, threshold: 5, closed: 2, open: 0,
      episodes: [{ episode: 1, status: "closed", start: "2022-02-21", end: "2022-03-08", size: 18.2, startMove: 5.1, sessionsAfter: 20 },
        { episode: 2, status: "closed", start: "2026-06-10", end: "2026-06-16", size: 6.4, startMove: 5.3, sessionsAfter: 20 }] },
    { key: "rupee_down_2pct_month", label: "Rupee down 2% in a month", rule: "the rupee weakened 2% or more against the dollar in a month", series: "USD/INR", source: "RBI",
      publicationLagDays: 1, seriesFirst: null, seriesLast: null, unit: "per cent", spanDays: 30, threshold: 2, closed: 0, open: 0, episodes: [] },
  ],
  rows: [arow("_nifty500", "the Nifty 500", 0, 5, { entityType: "index" }), arow("paints", "Paints", 30, 5), arow("banks", "Banks", 3, 5),
    arow("aviation", "Aviation", 12, 5, { status: "n_too_small", n: 5, median: null, q1: null, q3: null, iqr: null, hitRate: null }), arow("banks", "Banks", 3, 1, { median: -0.1 })],
  coverage: { driver: "crude-oil", first: "2026-12-01", last: "2026-12-10", why: null, line: "Articles a day in GDELT's files that FinLit linked to this driver.",
    episodes: [{ episode: 1, start: "2022-02-21", end: "2022-03-08", days: 0, articles: 0, perDay: null, why: "GDELT coverage is held from 1 Dec 2026; this episode is earlier." },
      { episode: 2, start: "2026-06-10", end: "2026-06-16", days: 0, articles: 0, perDay: null, why: "GDELT coverage is held from 1 Dec 2026; this episode is earlier." }] },
};
const EVENTS = (kind: string) => ({
  caption: "Past co-movement, not a forecast.", disclaimer: "These figures describe how a sector's return differed. Information only, not investment advice.", method: [], windows: ["0_1", "0_5", "m1_5"],
  minN: 8, snapshot: { snapshotId: "a1b2c3", asOf: "2026-12-05", computedAt: null },
  kinds: [{ key: "usfda", label: "US FDA actions", how: "Warning letters and import alerts naming an Indian drug maker.", measured: "", identification: "rules", note: null, found: 14, used: 11 }],
  rows: kind ? [{ kind, entityType: "sector", entity: "pharma", name: "Pharma", window: "0_5", status: "ok", n: 11, nNeeded: 8, meanCar: -0.9, medianCar: -0.6, positiveShare: 0.36,
    signP: 0.55, placeboP: 0.21, sampleStart: "2019-01-01", sampleEnd: "2026-11-01", line: "Over 11 US FDA actions ..." }] : [],
});

const data = vi.hoisted(() => ({ closed: false, plan: false, calls: [] as string[] }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: !data.closed, adminOnly: false };
    if (data.closed) throw new real.ApiError(403, { status: "desk_closed", detail: "closed" } as never);
    if (url.startsWith("/api/world/sector-heat")) {
      if (data.plan) throw new real.ApiError(403, { status: "plan_required", detail: "Gold", plan: "gold" } as never);
      return HEAT(url.endsWith("7d") ? "7d" : "24h");
    }
    if (url.startsWith("/api/world/analogs")) return ANALOGS;
    if (url.startsWith("/api/world/events")) return EVENTS(new URL(url, "http://x").searchParams.get("kind") || "");
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(() => { cleanup(); data.closed = false; data.plan = false; data.calls.length = 0; });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const show = (path = "/world/sectors", open = true) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><UIProvider><SectorAccess.Provider value={open}><Where /><Routes>
      <Route path="/world/sectors" element={<WorldSectorsPage />} /><Route path="/world" element={<p>the desk</p>} /></Routes></SectorAccess.Provider></UIProvider></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;

describe("Sector heat (Part 17)", () => {
  it("draws the grid in NSE's order under macro sectors, columns in the library's order, with the label, breadth and legend", async () => {
    show();
    const grid = await screen.findByTestId("wsh-grid");
    expect(screen.getAllByText(NOT_A_FORECAST).length).toBeGreaterThan(0);
    const heads = [...grid.querySelectorAll("thead th")].map((h) => h.querySelector("a")?.textContent || h.textContent);
    expect(heads.slice(0, 4)).toEqual(["Sector", "Stocks rising (Sector Pulse)", "Crude oil", "Gold"]);
    const rows = [...grid.querySelectorAll("tbody th[scope=row]")].map((h) => h.textContent);
    expect(rows).toEqual(["Chemicals", "Consumer Durables", "Financial Services"]);
    expect([...grid.querySelectorAll("tbody th[scope=rowgroup]")].map((h) => h.textContent)).toEqual(["Commodities", "Consumer Discretionary", "Financial Services"]);
    const cell = screen.getByTestId("wsh-cell-IN0202-crude-oil");
    expect(cell.getAttribute("href")).toBe("/world?tagged=crude-oil&reach=IN0202&hours=24");
    expect(cell.className).toContain("wsh-s4");
    expect(cell.getAttribute("aria-label")).toMatch(/^Crude oil and Consumer Durables: intensity 69 of 100/);
    expect(within(grid).getAllByText("No channel rule links this driver to this sector.").length).toBe(4);
    expect(within(grid).getByRole("link", { name: "61%" }).getAttribute("href")).toBe("/sectors/consumer-durables?show=sectors");
    expect(within(grid).getByText(/only 5 stocks are counted/)).toBeTruthy();       // a dash with its reason (for a screen reader and on hover)
    expect(within(grid).getByText("Only 5 stocks")).toBeTruthy();                   // ... and a few words of it in sight
    expect(within(grid).getByText("No figure")).toBeTruthy();                       // a reason without its short words still shows some
    expect(within(grid).getByTitle("Sector Pulse has no group for this sector in its current data set.")).toBeTruthy();
    const legend = screen.getByLabelText("Legend");
    expect(within(legend).getByText(/intensity has no direction/)).toBeTruthy();
    expect(within(legend).getByText("81–100")).toBeTruthy();
    expect(screen.getByText("It is not a recommendation. Information only, not investment advice.")).toBeTruthy();
  });

  it("keeps the header's description to one short line (never cut at 390 px) and never repeats it under the header", async () => {
    show();
    await screen.findByTestId("wsh-grid");
    expect(SECTORS_HEAD.length).toBeLessThanOrEqual(90);
    expect(screen.getAllByText(SECTORS_HEAD).length).toBeGreaterThan(0);
    expect(screen.queryByText(PAGE_LINE)).toBeNull();                               // the long line is the document description only
    const opening = (s: string) => s.split(/\s+/).slice(0, 5).join(" ");           // no other line on the page opens like the header
    const same = Array.from(document.querySelectorAll("p")).filter((p) => p.textContent !== SECTORS_HEAD && opening(p.textContent || "") === opening(SECTORS_HEAD));
    expect(same).toEqual([]);
  });

  it("shows the channel and the stories on hover or focus, and the cell opens the desk filtered to it", async () => {
    show();
    const cell = await screen.findByTestId("wsh-cell-IN0202-crude-oil");
    fireEvent.focus(cell);
    const tip = screen.getByTestId("wsh-tip");
    expect(within(tip).getByText("Crude oil · Consumer Durables")).toBeTruthy();
    expect(within(tip).getByText(RULE.line)).toBeTruthy();
    expect(within(tip).getByText(STORY.title)).toBeTruthy();
    expect(within(tip).getByText(/Direct link · Basic industry Paints/)).toBeTruthy();
    fireEvent.blur(cell);
    expect(screen.queryByTestId("wsh-tip")).toBeNull();
    fireEvent.click(cell);
    expect(where()).toBe("/world?tagged=crude-oil&reach=IN0202&hours=24");
  });

  it("keeps the 7-day window in the address and reads it", async () => {
    show();
    await screen.findByTestId("wsh-grid");
    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    expect(where()).toBe("/world/sectors?window=7d");
    await screen.findByText("3 stories");
    expect(data.calls).toContain("/api/world/sector-heat?window=7d");
  });

  it("gives a table view with every linked cell and each sector's breadth or its reason", async () => {
    show("/world/sectors?view=table");
    const t = await screen.findByTestId("wsh-table");
    const lines = [...t.querySelectorAll("tbody tr")].map((r) => r.querySelector("th")?.textContent);
    expect(lines).toEqual(["Consumer Durables", "Financial Services"]);
    expect(within(t).getAllByRole("link", { name: "Open 1 on the Global Desk" })[0].getAttribute("href")).toBe("/world?tagged=crude-oil&reach=IN0202&hours=24");
    expect(screen.getAllByText("Sector Pulse has no group for this sector in its current data set.").length).toBeGreaterThan(0);
  });

  it("shows the Gold lock to other plans and never asks for the readings", async () => {
    show("/world/sectors", false);
    expect(await screen.findByTestId("sector-locked")).toBeTruthy();
    for (const p of LOCK_POINTS) expect(screen.getByText(p)).toBeTruthy();
    expect(data.calls.some((u) => u.startsWith("/api/world/sector-heat"))).toBe(false);
  });

  it("shows the lock when the server answers plan_required, and the closed card while the desk is closed", async () => {
    data.plan = true;
    show();
    expect(await screen.findByTestId("sector-locked")).toBeTruthy();
    cleanup();
    data.plan = false; data.closed = true;
    show();
    expect(await screen.findByTestId("wsh-closed")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "The Global Desk is not open yet" })).toBeTruthy();
  });
});

describe("Analog explorer (Part 17)", () => {
  it("lists the sectors after the Nifty 500 in the taxonomy's order, keeps N on N-too-small rows, and switches horizon", async () => {
    show("/world/sectors?tab=analogs");
    const t = await screen.findByTestId("wsh-analogs");
    const names = [...t.querySelectorAll("tbody th")].map((h) => h.textContent);
    expect(names).toEqual(["Nifty 500 (its own return)", "Banks", "Aviation", "Paints"]);
    const small = [...t.querySelectorAll("tbody tr")][2];
    expect(within(small as HTMLElement).getByText("5")).toBeTruthy();
    expect(within(small as HTMLElement).getByText("N too small: 5 of 8 needed")).toBeTruthy();
    expect(within(t).getAllByText("+0.42%").length).toBe(3);
    expect(screen.getByText("Past co-movement, not a forecast. Computed by FinLit.")).toBeTruthy();
    expect(screen.getByRole("combobox").getAttribute("value") ?? (screen.getByRole("combobox") as HTMLSelectElement).value).toBe("brent_up_5pct_week");
    fireEvent.click(screen.getByRole("button", { name: "1 session" }));
    expect(where()).toBe("/world/sectors?tab=analogs&h=1");
    const t1 = await screen.findByTestId("wsh-analogs");
    expect([...t1.querySelectorAll("tbody th")].map((h) => h.textContent)).toEqual(["Banks"]);
  });

  it("puts GDELT coverage beside the episodes, with the reason where it is not held, and shows the event studies", async () => {
    show("/world/sectors?tab=analogs");
    expect(await screen.findByRole("heading", { name: "News coverage beside each episode" })).toBeTruthy();
    expect(screen.getAllByText(/GDELT coverage is held from 1 Dec 2026; this episode is earlier\./).length).toBe(2);
    const ev = await screen.findByTestId("wsh-events");
    expect(within(ev).getByText("Pharma")).toBeTruthy();
    expect(within(ev).getByText("-0.90%")).toBeTruthy();
    expect(screen.getByText(/Shipping chokepoint episodes are not among the analog triggers yet/)).toBeTruthy();
  });

  it("changes the trigger through the address", async () => {
    show("/world/sectors?tab=analogs");
    await screen.findByTestId("wsh-analogs");
    fireEvent.change(screen.getAllByRole("combobox")[0], { target: { value: "rupee_down_2pct_month" } });
    expect(where()).toBe("/world/sectors?tab=analogs&trigger=rupee_down_2pct_month");
  });
});

describe("worldSectors helpers", () => {
  it("formats moves and orders analog rows by the taxonomy, never a figure", () => {
    expect(pct(0.4)).toBe("+0.40%");
    expect(pct(null)).toBe("—");
    expect(moveText(HEAT("24h").columns[0].factor)).toBe("Brent crude (spot): +6.00 per cent from 8 Dec 2026 to 9 Dec 2026, 3.0 times its usual move.");
    expect(moveText(null)).toMatch(/^No market series/);
    const rows = analogRows([arow("z", "Z", 1, 5, { median: 9 }), arow("a", "A", 2, 5, { median: -9 }), arow("_nifty500", "the Nifty 500", 0, 5, { entityType: "index" })], 5);
    expect(rows.map((r) => r.entity)).toEqual(["_nifty500", "z", "a"]);
  });
});
