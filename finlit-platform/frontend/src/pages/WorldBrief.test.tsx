// @vitest-environment jsdom
// The India pre-open brief (/world/brief; Global Desk Part 11, task #641, docs/WORLD.md D89-D92) and its Dashboard card. The headline lines with
// their sources for every member; the full edition (every figure with its source and as-of, or a dash and the reason; stories with how each reaches
// India; the calendar's India angles; the AI-assisted summary with its label) for Gold and Platinum; the lock line otherwise; the desk-closed,
// sign-in and no-edition states; the past editions picker; "Automated brief" and the disclaimer. The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldBriefCard } from "../components/dashboard/WorldBriefCard";
import { briefUrl, type BriefView } from "../lib/worldBrief";
import { BRIEF_HEAD, BRIEF_LINE, WorldBriefPage } from "./WorldBrief";

const F = (key: string, label: string, valueText: string | null, o: Record<string, unknown> = {}) => (valueText
  ? { key, label, value: 1, unit: "pts", valueText, change: -1.47, changeText: "−1.47%", source: "Yahoo Finance", delay: "Delayed 15 min", when: "02:30 IST, 10 Dec", ...o }
  : { key, label, value: null, unit: "pts", why: `No ${label} figure is stored yet.`, ...o });
const HEADS = [
  { id: "gift", title: "GIFT Nifty", text: "GIFT Nifty 25,881.50 at 07:52 IST, 10 Dec: a market-implied level, not a forecast of the open.", source: "NSE IX · as of 07:52 IST, 10 Dec", href: "/world/markets" },
  { id: "us", title: "US close", text: "S&P 500 7,297.07 (−1.47%) (9 Dec).", source: "Yahoo Finance · as of 9 Dec", href: "/world/markets?tab=funds" },
  { id: "asia", title: "Asia", text: "Nikkei 225 50,120.30 (+0.44%).", source: "Yahoo Finance", href: "/world/markets" },
  { id: "markets", title: "Oil, rupee, yields", text: "Brent crude US$63.40/bbl (+0.63%).", source: "Yahoo Finance", href: "/world/markets" },
  { id: "flows", title: "FPI and DII", text: "Net flows in the cash market for 9 Dec: FPI −₹1,234.56 crore, DII +₹2,345.67 crore.", source: "NSDL · After the session", href: "/fii-dii" },
];
const BASE: BriefView = {
  day: "2026-12-10", edition: "morning", editionName: "Pre-open brief", dayKind: "trading", dayLine: "A trading day on the NSE.", weekday: "Thursday",
  builtAt: "2026-12-10T02:25:00+00:00", template: "2026-12-10.1", label: "Automated brief", labelNote: "Built by FinLit's template from FinLit's own stored figures.",
  what: "Built automatically before NSE's 09:00 pre-open.", headlines: HEADS, sources: ["Yahoo Finance", "NSDL"], late: false,
  disclaimer: "The brief describes figures and news already published. Information only, not investment advice.",
  past: [{ day: "2026-12-10", edition: "morning", editionName: "Pre-open brief", dayKind: "trading", builtAt: "2026-12-10T02:25:00+00:00" },
    { day: "2026-12-09", edition: "evening", editionName: "Evening wrap", dayKind: "trading", builtAt: "2026-12-09T15:00:00+00:00" }],
  full: false, locked: { line: "The full brief is part of the Gold and Platinum plans.", plans: ["gold", "platinum"], href: "/plans" },
};
const FULL: BriefView = {
  ...BASE, full: true, locked: undefined, ai: { text: "Overnight the S&P 500 closed at 7,297.07, down 1.47%.", label: "AI-assisted · Not reviewed" }, aiNote: "AI-assisted summary of the lines below.",
  body: {
    day: { date: "2026-12-10", weekday: "Thursday", kind: "trading", line: "A trading day on the NSE." },
    india_open: { kind: "gift", gift: F("giftnifty", "GIFT Nifty", "25,881.50", { source: "NSE IX" }) as never, line: "A market-implied level for the Nifty 50; not a forecast of the open.",
      gap: { line: "81.50 points (0.32%) above the Nifty 50's close of 9 Dec in FinLit's index store.", gap: 81.5, gapPct: 0.32 }, href: "/world/markets" },
    overnight: { title: "Overnight in New York", signal: F("overnight_india", "Overnight India signal", "+0.42%") as never, us: [F("sp500", "S&P 500", "7,297.07")] as never,
      india: [F("inda", "India fund (INDA)", "US$54.20")] as never, futures: [F("esf", "S&P 500 futures", null)] as never, usNote: null, href: "/world/markets?tab=funds" },
    asia: { title: "Asia this morning", items: [F("nikkei", "Nikkei 225", "50,120.30", { state: "open" })] as never, href: "/world/markets", note: "Asian markets open before India." },
    gauges: { title: "Rates and shipping", items: [F("fed_odds", "Fed path odds", null, { why: "Not stored in FinLit yet.", link: "https://www.atlantafed.org/x", linkLabel: "Atlanta Fed Market Probability Tracker" })] as never, href: "/world/gauges" },
    markets: { title: "Oil, the rupee and US yields", items: [F("usdinr", "Rupee per US dollar", "₹88.12", { source: "FBIL reference rate", when: "9 Dec" })] as never, href: "/world/markets" },
    flows: { fpi: F("fpi", "FPI net", "−₹1,234.56 crore", { source: "NSDL" }) as never, dii: F("dii", "DII net", null) as never, session: "2026-12-09",
      line: "Net flows in the cash market for 9 Dec: FPI −₹1,234.56 crore, DII no figure.", href: "/fii-dii" },
    stories: { title: "Overnight stories and how they reach India", why: null, href: "/world", items: [{
      id: 900, headline: "OPEC+ agrees to extend output cuts", outlet: "Reuters", url: "https://example.com", href: "/world/story/900", when: "07:40 IST, 10 Dec", outlets: 7,
      official: true, officialSource: "OPEC", importance: { score: 80, level: "high" }, summary: null, summaryLabel: null, facts: null,
      how: { state: "linked", why: null, drivers: [{ code: "crude", name: "Crude oil", match: "Strong match", move: "Brent +0.6% on the day", href: "/world/drivers/crude",
        lines: [{ name: "Paints", sector: "Chemicals", level: "Industry", effect: "Costs", line: "Crude derivatives are a large share of paint makers' raw materials.", channel: "Input costs" }] }] },
      reaches: { sectors: [{ code: "IN0301", name: "Oil, Gas & Consumable Fuels", href: "/world?reach=IN0301" }], shares: [{ symbol: "ONGC", name: "ONGC", href: "/stocks/ONGC" }] } }] },
    calendar: { title: "Today's calendar", why: null, href: "/world/calendar", items: [{
      id: 1, day: "2026-12-10", ist: "19:00 IST", time: "19:00", allDay: false, country: "US", countryName: "United States", title: "CPI (Nov)", importance: 3,
      importanceLabel: "High for India", category: "Inflation", angle: "Sets the tone for rates in India.", angleWhy: null, driverHref: null, driverName: null,
      actual: null, actualWhy: "Due 19:00 IST", prior: "3.0%", priorWhy: null, expected: { value: "2.9%", label: "Consensus", source: "Nasdaq" }, source: "Nasdaq", sourceUrl: null }] },
  },
};
const data = vi.hoisted(() => ({ view: null as unknown, status: { desk: true, adminOnly: false }, err: 0, urls: [] as string[] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.urls.push(url);
    if (url === "/api/world/status") return data.status;
    if (data.err) throw new real.ApiError(data.err, { status: data.err === 403 ? "desk_closed" : "auth_required" } as never);
    return data.view;
  } };
});
afterEach(() => { cleanup(); data.view = null; data.status = { desk: true, adminOnly: false }; data.err = 0; data.urls = []; });

const wrap = (el: ReactElement, path = "/world/brief") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/world/brief" element={el} /><Route path="/dashboard" element={el} /></Routes></MemoryRouter>
  </QueryClientProvider>);

describe("India pre-open brief page (task #641)", () => {
  it("gives every member the headline lines with their sources, the label, the lock line and the disclaimer", async () => {
    data.view = BASE;
    wrap(<WorldBriefPage />);
    expect(await screen.findByRole("heading", { level: 1, name: "India pre-open brief" })).toBeTruthy();
    expect(await screen.findByRole("heading", { level: 2, name: "Pre-open brief · Thursday 10 December 2026" })).toBeTruthy();
    expect(screen.getByText("Automated brief")).toBeTruthy();
    expect(screen.getByText(HEADS[0].text)).toBeTruthy();
    expect(screen.getByText("NSDL · After the session")).toBeTruthy();
    expect(screen.getByText("The full brief is part of the Gold and Platinum plans.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "See the Gold and Platinum plans" }).getAttribute("href")).toBe("/plans");
    expect(screen.queryByText("Overnight in New York")).toBeNull();
    expect(screen.getByText(/Information only, not investment advice\./)).toBeTruthy();
  });

  it("gives Gold and Platinum the full edition: figures with source and as-of, dashes with reasons, stories with how they reach India, the calendar's angles, the AI text with its label", async () => {
    data.view = FULL;
    wrap(<WorldBriefPage />);
    expect(await screen.findByText("Overnight the S&P 500 closed at 7,297.07, down 1.47%.")).toBeTruthy();
    expect(screen.getByText(/AI-assisted · Not reviewed/)).toBeTruthy();
    const ny = screen.getByRole("heading", { level: 2, name: "Overnight in New York" }).closest("section")!;
    expect(within(ny).getByText("7,297.07")).toBeTruthy();
    expect(within(ny).getAllByText("Yahoo Finance · Delayed 15 min · as of 02:30 IST, 10 Dec").length).toBeGreaterThan(0);
    expect(within(ny).getByText("No S&P 500 futures figure is stored yet.")).toBeTruthy();       // a dash with its reason, never a figure
    expect(screen.getByText("81.50 points (0.32%) above the Nifty 50's close of 9 Dec in FinLit's index store.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "OPEC+ agrees to extend output cuts" }).getAttribute("href")).toBe("/world/story/900");
    expect(screen.getByText("Crude derivatives are a large share of paint makers' raw materials.")).toBeTruthy();
    const reach = screen.getByRole("list", { name: "Indian sectors and shares this story reaches" });   // task #646
    expect(within(reach).getAllByRole("link").map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Oil, Gas & Consumable Fuels", "/world?reach=IN0301"], ["ONGC", "/stocks/ONGC"]]);
    expect(screen.getByText("Sets the tone for rates in India.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Atlanta Fed Market Probability Tracker" }).getAttribute("href")).toBe("https://www.atlantafed.org/x");
    expect(screen.queryByText("The full brief is part of the Gold and Platinum plans.")).toBeNull();
  });

  it("opens a past edition from the picker", async () => {
    data.view = BASE;
    wrap(<WorldBriefPage />);
    const pick = await screen.findByRole("combobox");
    fireEvent.change(pick, { target: { value: "2026-12-09|evening" } });
    await screen.findByText(HEADS[0].text);
    expect(data.urls).toContain("/api/world/brief?date=2026-12-09&edition=evening");
  });

  it("says when the desk is closed, when a reader must sign in, and when no edition is stored yet", async () => {
    data.status = { desk: false, adminOnly: false };
    wrap(<WorldBriefPage />);
    expect(await screen.findByRole("heading", { name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(data.urls).not.toContain("/api/world/brief");
    cleanup();
    data.status = { desk: true, adminOnly: false }; data.err = 401;
    wrap(<WorldBriefPage />);
    expect(await screen.findByRole("heading", { name: "Sign in to read the brief" })).toBeTruthy();
    cleanup();
    data.err = 0; data.view = { empty: true, why: "No brief is stored yet: the world-brief job builds the first one at 07:50 IST.", disclaimer: "Information only, not investment advice." };
    wrap(<WorldBriefPage />);
    expect(await screen.findByText("No brief is stored yet: the world-brief job builds the first one at 07:50 IST.")).toBeTruthy();
  });

  it("keeps the header to one short line (never cut by the two-line clamp on a phone); the longer line is in the footer", async () => {
    expect(BRIEF_HEAD.length).toBeLessThanOrEqual(90);
    data.view = BASE;
    wrap(<WorldBriefPage />);
    expect(await screen.findByText(BRIEF_HEAD)).toBeTruthy();
    expect(await screen.findByText(BRIEF_LINE)).toBeTruthy();
  });

  it("asks the route with a checked day and edition only", () => {
    expect(briefUrl()).toBe("/api/world/brief");
    expect(briefUrl("2026-12-09", "evening")).toBe("/api/world/brief?date=2026-12-09&edition=evening");
    expect(briefUrl("9 Dec", "noon")).toBe("/api/world/brief");
  });
});

describe("Dashboard card: India pre-open brief (task #641)", () => {
  it("shows the latest edition's first four lines with their sources and links to the page", async () => {
    data.view = { ...BASE, dayKind: "weekend" };
    wrap(<WorldBriefCard />, "/dashboard");
    expect(await screen.findByText(HEADS[0].text)).toBeTruthy();
    expect(screen.getByText("Pre-open brief · Thu 10 Dec · Weekend edition · Automated brief")).toBeTruthy();
    expect(screen.getByText(HEADS[3].text)).toBeTruthy();
    expect(screen.queryByText(HEADS[4].text)).toBeNull();
    expect(screen.getByRole("link", { name: "Read the brief →" }).getAttribute("href")).toBe("/world/brief");
  });
  it("gives the reason in one line when no edition is stored yet", async () => {
    data.view = { empty: true, why: "No brief is stored yet: the world-brief job builds the first one at 07:50 IST." };
    wrap(<WorldBriefCard />, "/dashboard");
    expect(await screen.findByText("No brief is stored yet: the world-brief job builds the first one at 07:50 IST.")).toBeTruthy();
  });
});
