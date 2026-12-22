// @vitest-environment jsdom
// Global Desk Part 8 (docs/WORLD.md, task #582): the economic calendar (/world/calendar). The tiles (policy meetings with the Fed path odds link,
// business surveys with their credit, world macro with source, delay and as-of), the list by IST day with every cell a value or a dash with its
// reason, the India angle and the driver link, the filters kept in the address (country, importance, category), the week view, the TradingView tab,
// the closed state while the world_desk switch is off and the admin-only banner. The figures here are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldCalendarPage } from "./WorldCalendar";
import type { CalEvent, CalendarView } from "../lib/worldCalendar";

const ev = (o: Partial<CalEvent>): CalEvent => ({ id: 1, key: "k1", country: "US", countryName: "United States", code: "us-core-cpi", title: "Core CPI (MoM)",
  at: "2026-12-10T13:30:00+00:00", day: "2026-12-10", ist: "Thu 10 Dec, 19:00 IST", time: "19:00", allDay: false, timeNote: null, importance: 3,
  importanceLabel: "High for India", category: "inflation", categoryLabel: "Inflation", driver: "us-fed", driverName: "US Federal Reserve", driverHref: "/world/drivers/us-fed",
  eventType: "inflation-data", angle: "US inflation shapes the Fed's path and the dollar.", angleWhy: null, actual: null, actualWhy: "Not released yet",
  prior: "0.2%", priorWhy: null, forecast: { value: "0.3%", kind: "consensus", label: "Consensus", source: "Nasdaq", asOf: "2026-12-09", url: null }, forecastWhy: null,
  surprise: null, valuesSource: "Nasdaq", valuesAt: "2026-12-09T02:00:00+00:00", source: { id: "nasdaq-econ-calendar", name: "Nasdaq", url: "https://www.nasdaq.com/market-activity/economic-calendar",
    credit: "Source: Nasdaq economic calendar." }, status: "scheduled", edited: false, note: null, ...o });
const EVENTS: CalEvent[] = [
  ev({ id: 1, key: "a", country: "IN", countryName: "India", code: "in-pmi-mfg", title: "HSBC India Manufacturing PMI", day: "2026-12-09", ist: "Wed 9 Dec, 10:30 IST",
    time: "10:30", importance: 2, importanceLabel: "Medium for India", category: "pmi", categoryLabel: "Business surveys", driver: "india-activity", driverName: "India activity",
    driverHref: "/world/drivers/india-activity", angle: "Factory activity in India.", actual: "57.1", actualWhy: null, prior: "56.5",
    forecast: { value: "56.8", kind: "consensus", label: "Consensus", source: "Nasdaq", asOf: "2026-12-08", url: null },
    surprise: { against: "consensus", diff: 0.3, text: "0.3 above the consensus" } }),
  ev({ id: 2, key: "b" }),
  ev({ id: 3, key: "c", country: "US", code: "us-cpi", title: "CPI (MoM)", forecast: { value: "+0.24% m/m", kind: "nowcast", label: "Nowcast for Nov CPI",
    source: "Cleveland Fed", asOf: "2026-12-04", url: "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting" } }),
  ev({ id: 4, key: "d", country: "ZA", countryName: "South Africa", code: null, title: "S&P Global Manufacturing PMI", importance: 1, importanceLabel: "Low for India",
    category: "other", categoryLabel: "Other", driver: null, driverName: null, driverHref: null, angle: null, angleWhy: "No India angle written for this release yet.",
    prior: null, priorWhy: "Not given by the source", forecast: null, forecastWhy: "No consensus from Nasdaq and no nowcast for this release" }),
  ev({ id: 5, key: "e", country: "IN", countryName: "India", code: "in-cpi", title: "CPI (YoY)", day: "2026-12-12", ist: "Sat 12 Dec, 16:00 IST", time: "16:00",
    forecast: null, forecastWhy: "No consensus from Nasdaq, and no survey median entered for this release yet", prior: null, priorWhy: "Not given by the source" }),
  // task #654: a Nasdaq row whose forecast and prior Nasdaq left blank, filled from the ForexFactory stand-in, each naming its source
  ev({ id: 6, key: "f", code: "us-claims", title: "Initial Jobless Claims", importance: 2, importanceLabel: "Medium for India", category: "jobs", categoryLabel: "Jobs",
    actual: "188K", actualWhy: null, prior: "181K", priorSource: "ForexFactory",
    forecast: { value: "192K", kind: "consensus", label: "Forecast", source: "ForexFactory", asOf: "2026-12-09", url: null } }),
];
const VIEW: CalendarView = {
  from: "2026-12-08", to: "2026-12-21", today: "2026-12-09", events: EVENTS,
  countries: [{ code: "IN", name: "India", n: 2 }, { code: "US", name: "United States", n: 2 }, { code: "ZA", name: "South Africa", n: 1 }],
  focus: ["IN", "US", "EA", "GB", "JP", "CN"], categories: [{ id: "inflation", name: "Inflation" }, { id: "pmi", name: "Business surveys" }],
  importance: [{ id: 3, name: "High for India" }, { id: 2, name: "Medium for India" }, { id: 1, name: "Low for India" }],
  tiles: {
    pmi: { note: "A reading above 50 means more firms reported growth than decline.", items: [
      { code: "in-pmi-mfg", label: "India manufacturing", title: "HSBC India Manufacturing PMI", value: "57.1", prior: "56.5", change: 0.6, side: "above 50", released: "2026-12-01",
        source: "Nasdaq economic calendar", credit: "Source: S&P Global PMI.", points: [["2026-11-01", 56.5], ["2026-12-01", 57.1]], why: null },
      { code: "cn-pmi-nbs", label: "China official manufacturing", value: null, why: "No release read since FinLit began keeping this series" }] },
    policy: { fedOdds: { label: "Fed path odds", source: "Atlanta Fed Market Probability Tracker", url: "https://www.atlantafed.org/research-and-data/data/market-probability-tracker",
      note: "Market-implied chances for the Fed's next meetings." }, items: [
      { code: "in-rbi-policy", country: "IN", title: "RBI repo rate decision (MPC)", source: "RBI", next: null, nextWhy: "No date entered yet: FinLit's editors enter the RBI's schedule from its press release",
        last: { value: "5.50%", prior: "5.75%", ist: "Fri 5 Dec, 10:00 IST", source: "Nasdaq" }, lastWhy: null },
      { code: "us-fomc", country: "US", title: "FOMC rate decision", source: "Federal Reserve", next: { at: "2026-12-09T19:00:00+00:00", ist: "Thu 10 Dec, 00:30 IST", note: null },
        nextWhy: null, last: null, lastWhy: "No decision figure read yet" }] },
    macro: [
      { key: "us10y", label: "US 10-year yield", unit: "%", value: 4.12, asOf: "2026-12-07", d1: -0.03, w1: 0.1, line: [["2026-12-04", 4.15], ["2026-12-07", 4.12]],
        source: "Federal Reserve (H.15)", delay: "End of day", credit: "Source: Federal Reserve.", why: null, driver: "us-yields", driverName: "US yields",
        driverHref: "/world/drivers/us-yields", angle: "Higher US yields tend to draw money towards US bonds." },
      { key: "gold", label: "Gold", unit: "US$/oz", value: null, asOf: null, d1: null, w1: null, line: [], source: null, delay: null, credit: null,
        why: "No close stored yet; the world-markets job loads the figures every hour.", driver: "gold", driverName: "Gold", driverHref: "/world/drivers/gold", angle: "India imports most of its gold." }],
  },
  sources: [{ id: "nasdaq-econ-calendar", name: "Nasdaq economic calendar", credit: "Source: Nasdaq economic calendar.", url: "https://www.nasdaq.com/", state: "failing", lastSuccess: null }],
  ran: "2026-12-09T01:00:00+00:00", fullAt: "2026-12-09T01:00:00+00:00", fullBy: "the ForexFactory weekly calendar (standing in for Nasdaq)", problems: [], timeNote: "Times are in IST (India Standard Time), converted from each source's own clock.",
  disclaimer: "It is not a recommendation. Information only, not investment advice.", builtAt: "2026-12-09T02:00:00+00:00",
};

const data = vi.hoisted(() => ({ closed: false, adminOnly: false, calls: [] as string[] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: !data.closed, adminOnly: data.adminOnly };
    if (data.closed) throw new real.ApiError(403, { status: "desk_closed", detail: "closed" } as never);
    if (url.startsWith("/api/world/calendar")) return VIEW;
    if (url === "/api/world/widgets") return { widgets: {} };
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});
afterEach(() => { cleanup(); data.closed = false; data.adminOnly = false; data.calls.length = 0; });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const show = (path = "/world/calendar") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes><Route path="/world/calendar" element={<WorldCalendarPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;
const cal = () => within(screen.getByRole("region", { name: "Calendar" }));

describe("Economic calendar (Part 8)", () => {
  it("shows the policy, survey and macro tiles, each value with its source and date, each blank with its reason", async () => {
    show();
    const pol = (await screen.findByRole("heading", { name: "Policy meetings" })).closest("section")!;
    expect(within(pol).getByText("Thu 10 Dec, 00:30 IST")).toBeTruthy();
    expect(within(pol).getByText(/No date entered yet: FinLit's editors enter the RBI's schedule/)).toBeTruthy();
    expect(within(pol).getByRole("link", { name: /Fed path odds: Atlanta Fed Market Probability Tracker/ }).getAttribute("href")).toMatch(/^https:\/\/www\.atlantafed\.org\//);
    const pmi = screen.getByRole("heading", { name: "Business surveys (PMI)" }).closest("section")!;
    expect(within(pmi).getByText("57.1")).toBeTruthy();
    expect(within(pmi).getByText("+0.6 on the month")).toBeTruthy();
    expect(within(pmi).getByText(/Source: S&P Global PMI\./)).toBeTruthy();
    expect(within(pmi).getByText("No release read since FinLit began keeping this series")).toBeTruthy();
    const mac = screen.getByRole("heading", { name: "World macro, read for India" }).closest("section")!;
    expect(within(mac).getByText("4.12%")).toBeTruthy();
    expect(within(mac).getByText("−0.03 pts on the day")).toBeTruthy();
    expect(within(mac).getByText(/Federal Reserve \(H\.15\) · End of day · As of 7 Dec 2026/)).toBeTruthy();
    expect(within(mac).getByText(/No close stored yet/)).toBeTruthy();
    expect(within(mac).getByRole("link", { name: "Driver: US yields" }).getAttribute("href")).toBe("/world/drivers/us-yields");
  });

  it("lists the events by IST day with every cell filled or explained, the India angle, the driver link and the source", async () => {
    show();
    const day = (await screen.findByRole("heading", { name: /Wednesday 9 Dec/ })).closest("section")!;
    const row = within(day).getByText("HSBC India Manufacturing PMI").closest("tr")!;
    expect(within(row).getByText("10:30")).toBeTruthy();
    expect(within(row).getByText("57.1")).toBeTruthy();
    expect(within(row).getByText("0.3 above the consensus")).toBeTruthy();
    expect(within(row).getByText("Factory activity in India.")).toBeTruthy();
    expect(within(row).getByRole("link", { name: "Driver: India activity" }).getAttribute("href")).toBe("/world/drivers/india-activity");
    expect(within(row).getByRole("link", { name: "Nasdaq" })).toBeTruthy();
    expect(within(row).getByText(/Figures read/)).toBeTruthy();
    const thu = screen.getByRole("heading", { name: /Thursday 10 Dec/ }).closest("section")!;
    expect(within(thu).getAllByText("Not released yet").length).toBeGreaterThan(0);
    const nc = within(thu).getByText("CPI (MoM)").closest("tr")!;
    expect(within(nc).getByText("+0.24% m/m")).toBeTruthy();
    expect(within(nc).getByRole("link", { name: "Cleveland Fed" })).toBeTruthy();
    const sat = screen.getByRole("heading", { name: /Saturday 12 Dec/ }).closest("section")!;
    expect(within(sat).getByText(/no survey median entered for this release yet/)).toBeTruthy();
    expect(within(sat).getByText("Not given by the source")).toBeTruthy();
    // task #654: the stand-in's figures on a Nasdaq row name their own source, and the page says which calendar gave the last full read
    const claims = within(thu).getByText("Initial Jobless Claims").closest("tr")!;
    expect(within(claims).getByText("from ForexFactory")).toBeTruthy();
    expect(within(claims).getByText("192K")).toBeTruthy();
    expect(within(claims).getAllByText(/ForexFactory/).length).toBe(2);                  // the forecast cell's source and the prior's
    expect(screen.getByText(/Last full read .*, from the ForexFactory weekly calendar \(standing in for Nasdaq\)\./)).toBeTruthy();
    // by default only medium and high for India: the South African row (low) waits behind "All"
    expect(screen.queryByText("S&P Global Manufacturing PMI")).toBeNull();
  });

  it("keeps the filters in the address: importance, country (Other = outside the focus list) and category", async () => {
    show("/world/calendar?min=1");
    await screen.findByText("S&P Global Manufacturing PMI");
    expect(screen.getByText("No India angle written for this release yet.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^India/ }));
    expect(where()).toContain("c=IN");
    expect(cal().queryByText("Core CPI (MoM)")).toBeNull();
    expect(cal().getByText("HSBC India Manufacturing PMI")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^Other countries/ }));
    expect(where()).toMatch(/c=IN%2COT|c=IN,OT/);
    expect(cal().getByText("S&P Global Manufacturing PMI")).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox", { name: "Category" }), { target: { value: "pmi" } });
    expect(where()).toContain("cat=pmi");
    expect(cal().queryByText("CPI (YoY)")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "High for India" }));
    expect(where()).toContain("min=3");
    expect(await screen.findByRole("heading", { name: "No event in this filter" })).toBeTruthy();
  });

  it("has a week view from Monday to Sunday and moves a week at a time", async () => {
    show("/world/calendar?view=week&from=2026-12-09");
    const week = await screen.findByRole("list", { name: /Week from Monday 7 Dec/ });
    expect(within(week).getAllByRole("heading").length).toBe(7);
    expect(within(week).getByText("Core CPI (MoM)")).toBeTruthy();
    expect(data.calls).toContain("/api/world/calendar?from=2026-12-07&to=2026-12-13");
    fireEvent.click(screen.getByRole("button", { name: "Later →" }));
    expect(where()).toContain("from=2026-12-14");
  });

  it("has a TradingView tab", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: "TradingView calendar" }));
    expect(where()).toContain("tab=tv");
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("shows the sources with their state and credit, and the disclaimer", async () => {
    show();
    const src = (await screen.findByRole("heading", { name: "Where the calendar comes from" })).closest("section")!;
    expect(within(src).getByText("Not answering")).toBeTruthy();
    expect(within(src).getByText(/Source: Nasdaq economic calendar\./)).toBeTruthy();
    expect(within(src).getByText(/not investment advice/)).toBeTruthy();
  });

  it("shows the closed card while the Global Desk is off, and the admin banner to administrators", async () => {
    data.closed = true;
    show();
    expect(await screen.findByRole("heading", { name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "See the Global Desk sources" }).getAttribute("href")).toBe("/world/sources");
    expect(data.calls.some((u) => u.startsWith("/api/world/calendar"))).toBe(false);
    cleanup();
    data.closed = false; data.adminOnly = true;
    show();
    expect(await screen.findByText(/Administrators only: members see this page once the Global Desk switch is on/)).toBeTruthy();
  });
});

// Task #660 part R, signed-in views checked with fixtures (the desk answers 403 desk_closed to members): 24-d2 (the Policy meetings and PMI tiles size
// to their own content, so the shorter one has no empty space) and 24-ph2 (the phone card: time and country on one small line, Actual / Forecast /
// Prior side by side, the source on one line; the country chips one sideways row).
describe("task #660 R: the calendar's tiles and phone cards", () => {
  it("24-d2 / 24-ph2: the tiles are not stretched and the phone card rule is the compact one", async () => {
    const { readFileSync } = await import("node:fs"); const { resolve } = await import("node:path");
    const c = readFileSync(resolve(process.cwd(), "src/styles/world-calendar.css"), "utf8");
    expect(c).toMatch(/\.wdc-tiles \{ align-items: start; \}/);
    const phone = c.slice(c.lastIndexOf("@media (max-width: 759px)"));
    expect(phone).toMatch(/\.wdc-t \.wdc-c-time, \.wdc-t \.wdc-c-cty \{ order: -2;/);
    expect(phone).toMatch(/\.wdc-t \.wdc-c-time::before, \.wdc-t \.wdc-c-cty::before \{ display: none; \}/);
    expect(phone).toMatch(/\.wdc-f-row\[aria-label="Countries"\] \{ flex-wrap: nowrap; overflow-x: auto;/);
    show();
    const pol = (await screen.findByRole("heading", { name: "Policy meetings" })).closest("section")!;
    expect(pol.parentElement!.className).toBe("wdc-tiles");
    const row = document.querySelector("table.wdc-t tbody tr")!;
    expect(row.querySelector("td.wdc-c-time")!.getAttribute("data-l")).toBe("Time (IST)");   // the label is still there for screen readers and the desktop table
  });
});
