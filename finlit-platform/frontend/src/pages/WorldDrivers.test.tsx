// @vitest-environment jsdom
// Global Desk Part 9 (docs/WORLD.md, task #580): the driver library (/world/drivers). Pick a driver, then the flow: its move, each channel, the NSE
// sectors and industries it touches with the direction (a word and a mark) and why; company notes; the direction filter kept in the address; the
// "By sector" view; the market reading; the closed state while the world_desk switch is off; the admin-only banner. The rules here are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldDriversPage } from "./WorldDrivers";
import { filterChannels, readingChange, readingValue, pulseHref, type DriverChannel, type Reading, type Rule } from "../lib/worldDrivers";

const LABELS = { effect: { tailwind: "Tailwind", headwind: "Headwind", mixed: "Mixed" }, effectLine: { tailwind: "", headwind: "", mixed: "" },
  strength: { strong: "Direct link", moderate: "Clear link", weak: "Indirect link" }, level: { sector: "Sector", industry: "Industry", basic_industry: "Basic industry" },
  basis: { importer: "Importer", exporter: "Exporter", overseas: "Overseas plant", business: "Business tied to it" } };
const COMMON = { labels: LABELS, reverseNote: "When crude falls, the same channels tend to work the other way.", disclaimer: "It is not a forecast and not a recommendation.",
  asOf: "2026-12-07T00:00:00Z" };
const SRC = { title: "Petroleum statistics", url: "https://example.com/ppac", publisher: "Example cell", date: "2026-12-07" };
const rule = (o: Partial<Rule>): Rule => ({ id: 1, channel: "input-cost", level: "industry", levelLabel: "Industry", code: "IN050201", name: "Paints", sector: "Chemicals",
  industry: "Paints", macroSector: "Commodities", effect: "headwind", effectLabel: "Headwind", tends: "pay more for raw materials", why: "Many paint inputs come from crude.",
  line: "When crude oil prices rise, companies in Paints tend to pay more for raw materials.", strength: "strong", strengthLabel: "Direct link", caveat: "",
  sources: [], companies: 12, pulse: { slug: "paints", name: "Paints", show: "industries" }, version: 1, updatedAt: null, ...o });
const CHANNELS: DriverChannel[] = [
  { code: "input-cost", name: "Input costs", line: "What companies pay for what they use.", mechanism: "input_cost", mechanismLabel: "Costs",
    rules: [rule({}), rule({ id: 2, name: "Airline", levelLabel: "Basic industry", level: "basic_industry", industry: "Transport Services", sector: "Services",
      tends: "face higher fuel bills", why: "Jet fuel is priced off crude.", caveat: "Fares can pass part of it on.", pulse: null, companies: null })], companies: [] },
  { code: "realisation", name: "Selling prices", line: "What companies get for what they sell.", mechanism: "realisation", mechanismLabel: "Revenue",
    rules: [rule({ id: 3, channel: "realisation", name: "Oil Exploration & Production", effect: "tailwind", effectLabel: "Tailwind", tends: "realise more per barrel",
      why: "Crude they pump is priced off world prices.", sources: [SRC] })],
    companies: [{ id: 9, channel: "realisation", symbol: "RELIANCE", name: "Reliance Industries Ltd", industry: "Petroleum Products", effect: "mixed", effectLabel: "Mixed",
      tends: "see costs and margins move together", why: "It refines imported crude and exports fuels.", line: "", basis: "exporter", basisLabel: "Exporter",
      strength: "moderate", strengthLabel: "Clear link", caveat: "", sources: [SRC] }] },
];
const READ: Reading = { key: "brent", label: "Brent crude", unit: "US$/bbl", value: 77.5, asOf: "2026-12-02", since: "2026-11-02", change: 10.7, changeUnit: "%",
  source: "Example markets", delay: "end of day", why: null };
const COUNTS = { channels: 2, targets: 3, sectors: 3, companies: 1, tailwind: 1, headwind: 2, mixed: 0 };
const SUMMARY = (code: string, name: string, family: string, familyLabel: string) => ({ code, name, family, familyLabel, cadence: "continuous", what: "Brent and WTI",
  move: "crude oil prices rise", moveLine: "When crude oil prices rise", note: "", reviewedBy: "FinLit team", reviewedAt: "2026-12-07T00:00:00Z", version: 1,
  reading: null, counts: COUNTS, sectors: ["Chemicals"], channelCodes: ["input-cost", "realisation"] });
const LIST = { ...COMMON, drivers: [SUMMARY("crude-oil", "Crude oil", "commodity", "Commodities"), SUMMARY("gold", "Gold", "commodity", "Commodities"),
  SUMMARY("us-rates", "US interest rates", "rates", "Rates")],
  channels: [{ code: "input-cost", name: "Input costs", line: "", mechanism: "input_cost", mechanismLabel: "Costs", rules: 2 }],
  counts: { drivers: 27, rules: 114, companies: 8, sectors: 21 } };
const DRIVER = { ...COMMON, drivers: [], channels: [], driver: { ...SUMMARY("crude-oil", "Crude oil", "commodity", "Commodities"), channelCodes: undefined,
  note: "Rupee moves change the rupee price too.", reading: READ, sources: [SRC], channels: CHANNELS, events: [{ code: "opec-meeting", name: "OPEC+ meeting" }] } };
const SECTORS = { ...COMMON, sectors: [
  { sector: "Chemicals", macroSector: "Commodities", counts: { drivers: 2, tailwind: 0, headwind: 2, mixed: 0 }, rules: [
    { driver: "crude-oil", driverName: "Crude oil", channel: "input-cost", channelName: "Input costs", level: "industry", name: "Paints", effect: "headwind", strength: "strong",
      line: "When crude oil prices rise, companies in Paints tend to pay more for raw materials." },
    { driver: "rupee", driverName: "The rupee", channel: "import-bill", channelName: "Import bill", level: "sector", name: "Chemicals", effect: "headwind", strength: "moderate",
      line: "When the rupee weakens against the dollar, companies in Chemicals tend to pay more for imported inputs." }] },
  { sector: "Information Technology", macroSector: "Information Technology", counts: { drivers: 1, tailwind: 1, headwind: 0, mixed: 0 }, rules: [
    { driver: "rupee", driverName: "The rupee", channel: "export-earnings", channelName: "Export earnings", level: "sector", name: "Information Technology", effect: "tailwind",
      strength: "strong", line: "When the rupee weakens against the dollar, companies in Information Technology tend to earn more rupees per dollar billed." }] }] };

const data = vi.hoisted(() => ({ closed: false, staleStatus: false, adminOnly: false, calls: [] as string[] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: !data.closed || data.staleStatus, adminOnly: data.adminOnly };
    if (data.closed) throw new real.ApiError(403, { status: "desk_closed", detail: "closed" } as never);
    if (url === "/api/world/drivers") return LIST;
    if (url === "/api/world/drivers/crude-oil") return DRIVER;
    if (url === "/api/world/drivers/gold") return { ...DRIVER, driver: { ...DRIVER.driver, code: "gold", name: "Gold", reading: null, note: "", channels: [CHANNELS[1]] } };
    if (url === "/api/world/sectors") return SECTORS;
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});
afterEach(() => { cleanup(); data.closed = false; data.staleStatus = false; data.adminOnly = false; data.calls.length = 0; });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const show = (path = "/world/drivers") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes>
      <Route path="/world/drivers" element={<WorldDriversPage />} /><Route path="/world/drivers/:code" element={<WorldDriversPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;

describe("Driver library (Part 9)", () => {
  it("opens on crude oil with the glance, the reading and the flow: driver, channels, sectors, direction and why", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Driver library" })).toBeTruthy();
    const glance = await screen.findByRole("list", { name: "The library at a glance" });
    expect(within(glance).getByText("27")).toBeTruthy();
    expect(within(glance).getByText("NSE sectors reached")).toBeTruthy();
    expect(await screen.findByRole("heading", { level: 2, name: "Crude oil" })).toBeTruthy();
    expect(screen.getByText("Brent crude")).toBeTruthy();
    expect(screen.getByText(/^US\$77\.50 per barrel$/)).toBeTruthy();
    expect(screen.getByText(/up 10\.7% since 2 Nov/)).toBeTruthy();
    expect(screen.getByText("When crude oil prices rise")).toBeTruthy();
    const input = screen.getByRole("list", { name: "Reached through input costs" });
    const paints = within(input).getByText("Paints").closest("li")!;
    expect(within(paints).getByText("Headwind")).toBeTruthy();
    expect(within(paints).getByText("Tends to pay more for raw materials.")).toBeTruthy();
    expect(within(paints).getByText(/Many paint inputs come from crude/)).toBeTruthy();
    expect(within(paints).getByText("12 listed companies")).toBeTruthy();
    expect(within(paints).getByRole("link", { name: "Paints on Sector Pulse" }).getAttribute("href")).toBe("/sectors/paints");
    expect(within(input).getByText("Fares can pass part of it on.")).toBeTruthy();
    const sell = screen.getByRole("list", { name: "Reached through selling prices" });
    expect(within(sell).getByRole("link", { name: "Reliance Industries Ltd" }).getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(within(sell).getByText(/Company note · Exporter/)).toBeTruthy();
    expect(screen.getByText(/Rupee moves change the rupee price too/)).toBeTruthy();
    expect(screen.getByText("OPEC+ meeting")).toBeTruthy();
    expect(screen.getByText(/Written and checked by the FinLit team; last reviewed 7 Dec 2026\. Never written by AI\./)).toBeTruthy();
    expect(screen.getByText("It is not a forecast and not a recommendation. Information only, not investment advice.")).toBeTruthy();   // task #645: ends with the fixed line
  });

  it("filters by direction and keeps it in the address; a channel left empty drops out", async () => {
    show();
    await screen.findByRole("heading", { level: 2, name: "Crude oil" });
    const dir = screen.getByRole("group", { name: "Direction" });
    expect((within(dir).getByRole("button", { name: /Mixed/ }) as HTMLButtonElement).disabled).toBe(false);   // the company note is mixed
    fireEvent.click(within(dir).getByRole("button", { name: /Tailwind/ }));
    expect(where()).toBe("/world/drivers?effect=tailwind");
    expect(screen.queryByRole("list", { name: "Reached through input costs" })).toBeNull();
    expect(screen.getByText("Oil Exploration & Production")).toBeTruthy();
    fireEvent.click(within(dir).getByRole("button", { name: "All" }));
    expect(screen.getByRole("list", { name: "Reached through input costs" })).toBeTruthy();
  });

  it("picks another driver from the chips or the phone select", async () => {
    show();
    await screen.findByRole("heading", { level: 2, name: "Crude oil" });
    const fam = screen.getByRole("group", { name: "Commodities drivers" });
    expect(within(fam).getByRole("button", { name: /Crude oil/ }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(fam).getByRole("button", { name: /Gold/ }));
    expect(where()).toBe("/world/drivers/gold");
    expect(await screen.findByRole("heading", { level: 2, name: "Gold" })).toBeTruthy();
    expect(screen.getByText(/No single market price shows this driver/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Driver"), { target: { value: "crude-oil" } });
    expect(where()).toBe("/world/drivers/crude-oil");
  });

  it("lists every driver that reaches an NSE sector in the By sector view", async () => {
    show("/world/drivers?view=sectors");
    expect(await screen.findByRole("heading", { level: 2, name: "Which drivers reach a sector" })).toBeTruthy();
    expect(await screen.findByText(/2 drivers reach Chemicals through 2 rules: 2 headwind\./)).toBeTruthy();
    expect(screen.getByRole("link", { name: "The rupee" }).getAttribute("href")).toBe("/world/drivers/rupee");
    fireEvent.change(screen.getByLabelText("NSE sector"), { target: { value: "Information Technology" } });
    expect(where()).toBe("/world/drivers?view=sectors&sector=Information+Technology");
    expect(screen.getByText(/earn more rupees per dollar billed/)).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "By driver" }));
    expect(where()).toBe("/world/drivers");
  });

  it("says the desk is not open yet while the switch is off, and links to the sources", async () => {
    data.closed = true;
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "See the Global Desk sources" }).getAttribute("href")).toBe("/world/sources");
    expect(data.calls).not.toContain("/api/world/drivers");                      // nothing is asked while the desk is closed
  });

  it("still shows the closed card when the list itself answers 403 (the switch went off after the status was read)", async () => {
    data.closed = true;
    data.staleStatus = true;
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(data.calls).toContain("/api/world/drivers");
  });

  it("tells an administrator the page is theirs only until the switch is on", async () => {
    data.adminOnly = true;
    show();
    expect(await screen.findByText(/Administrators only: members see this page once the Global Desk switch is on/)).toBeTruthy();
  });

  it("says when a driver does not exist", async () => {
    show("/world/drivers/nope");
    expect(await screen.findByRole("heading", { level: 2, name: "No such driver" })).toBeTruthy();
  });
});

describe("driver library helpers", () => {
  it("writes the reading and its change in words", () => {
    expect(readingValue(READ)).toBe("US$77.50 per barrel");
    expect(readingValue({ ...READ, unit: "%", value: 4.1234 })).toBe("4.12%");
    const fmt = () => "2 Nov";
    expect(readingChange(READ, fmt)).toBe("up 10.7% since 2 Nov");
    expect(readingChange({ ...READ, change: -0.15, changeUnit: "points" }, fmt)).toBe("down 0.15 points since 2 Nov");
    expect(readingChange({ ...READ, change: 0 }, fmt)).toBe("unchanged since 2 Nov");
    expect(readingChange({ ...READ, change: null }, fmt)).toBe("");
  });
  it("links a Sector Pulse group and filters channels by direction", () => {
    expect(pulseHref({ slug: "oil-gas", name: "Oil, Gas", show: "sectors" })).toBe("/sectors/oil-gas?show=sectors");
    expect(pulseHref(null)).toBeNull();
    expect(filterChannels(CHANNELS, "").length).toBe(2);
    expect(filterChannels(CHANNELS, "headwind").map((c) => c.code)).toEqual(["input-cost"]);
    expect(filterChannels(CHANNELS, "mixed").map((c) => [c.code, c.rules.length, c.companies.length])).toEqual([["realisation", 0, 1]]);
  });
});
