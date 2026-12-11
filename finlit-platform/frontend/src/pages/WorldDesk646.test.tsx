// @vitest-environment jsdom
// Task #646 (docs/WORLD.md D109-D112): only market-moving world news on the Global Desk. Each feed row and the reading pane show the Indian sectors
// (to their Sector Pulse page, or the desk filtered on the sector) and listed shares (to their company page) the story reaches; the pane says why the
// story is on the desk, or that it is not on the feed; importance v2's parts; the footer's note; Console's "Not market-moving (last 48 h)".
// The stories here are made up; the gate's own rules are tested in backend tests/test_world_market_gate.py.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldDeskPage } from "./WorldDesk";
import { WorldGateAdmin, keptLine, reasonOf, type GateView } from "../components/admin/WorldGateAdmin";
import { IMPORTANCE_NOTE, partsText, reachWhy, reasonText, sectorHref, shareHref, type DeskStory, type Market } from "../lib/worldDesk";

const MARKET: Market = {
  kept: true, code: "driver", reason: "kept: driver US Fed decision → Financial Services; Information Technology", notice: null,
  event: { code: "cb-rate-decision", name: "central bank rate decision" }, officialEvent: false, move: 1, reasonLabel: null,
  sectors: [
    { code: "IN0401", name: "Financial Services", weight: 1, via: "driver", why: "US Fed decision", industry: null, href: "/sectors/finance" },
    { code: "IN0801", name: "Information Technology", weight: 0.75, via: "driver", why: "US Fed decision", industry: null, href: "/world?reach=IN0801" },
    { code: "IN0301", name: "Oil, Gas & Consumable Fuels", weight: 0.5, via: "event", why: "central bank rate decision", industry: null },
    { code: "IN0201", name: "Automobile and Auto Components", weight: 0.5, via: "event", why: "central bank rate decision", industry: null },
  ],
  shares: [{ symbol: "HDFCBANK", name: "HDFC Bank Ltd", sector: "Financial Services", via: "named", href: "/stocks/HDFCBANK" }],
};
const imp = { score: 76.2, level: "high" as const, label: "High", parts: { reach: 31.1, move: 20, coverage: 15.1, recency: 10, official: 0 } };
const story = (o: Partial<DeskStory>): DeskStory => ({
  id: 1, title: "Fed raises rates by 25 basis points", lead: { url: "https://news.example/fed", outlet: "Example Wire", kind: "media", kindLabel: "Report",
    credit: "Example Wire", publishedAt: "2032-03-10T05:30:00Z", language: "en", translation: null },
  summary: null, facts: "Reported by 6 outlets.", outlets: 6, items: 6, outletsText: "6 outlets", firstSeen: "2032-03-10T05:00:00Z",
  lastSeen: "2032-03-10T05:30:00Z", firstSeenText: "10:30 IST", official: false, officialSource: null, hiddenTips: 0, hiddenText: null,
  languages: ["en"], region: "us", status: "open", version: 1, entities: [], importance: imp, driver: { code: "us-fed", name: "US Fed decision" },
  drivers: [{ code: "us-fed", name: "US Fed decision" }], sectors: [], countries: ["US"], tabs: ["world", "us"], markets: ["rates"], corporate: [],
  outletNames: ["Example Wire"], lastSeenText: "11:00 IST", lastSeenFull: "11:00 IST, 10 Mar 2032", market: MARKET, scope: "global", ...o });
const STORIES = [story({}), story({ id: 2, title: "Sensex falls 1% after the Fed", countries: ["IN"], scope: "domestic",
  market: { ...MARKET, sectors: MARKET.sectors.slice(0, 1), shares: [] } })];
const DROPPED = story({ id: 3, title: "PM greets citizens on Constitution Day", market: { ...MARKET, kept: false, code: "notice", notice: "greeting",
  reason: "dropped: a greeting, condolence or praise, no market event", reasonLabel: "a greeting, condolence or praise", sectors: [], shares: [] } });
const TOTALS = { open: 2, mediaItems24h: 9, outlets24h: 4, heldBack24h: 0, heldBackText: "", updated: "2032-03-10T05:50:00Z", updatedText: "Updated 11:20 IST" };
const chip = (id: string, label: string, n: number) => ({ id, label, n });
const COUNTS = { total: 2, tabs: [chip("world", "World", 2)], markets: [], corporate: [], countries: [], top20: 0, outlets: [], drivers: [], sectors: [],
  importance: [chip("high", "High", 2), chip("medium", "Medium and above", 2)], official: 0, languages: [], top20Codes: [], totals: TOTALS, asOf: "" };
const GATE: GateView = {
  hours: 48, stories: 702, kept: 312, dropped: 390,
  bySource: [{ source: "google-news-rss", kept: 244, dropped: 237 }, { source: "sebi-rss", kept: 0, dropped: 9 }],
  byReason: [{ code: "none", label: "no market link", n: 230 }, { code: "enforcement", label: "enforcement paperwork", n: 9 }],
  items: [
    { id: 9, title: "Appeal No. 7178 of 2026 filed by Babulal Sahu", outlet: null, url: "https://www.sebi.gov.in/x", source: "sebi-rss", lastSeen: "", when: "10:00 IST",
      outlets: 1, official: true, notice: "enforcement", code: "notice", reason: "dropped: enforcement paperwork, no market event", rules: "2026-12-11.1" },
    { id: 8, title: "Taylor Swift's reason for leaving", outlet: "Sportskeeda", url: "javascript:alert(1)", source: "google-news-rss", lastSeen: "", when: "09:00 IST",
      outlets: 1, official: false, notice: null, code: "none", reason: "dropped: no market link (names no world driver)", rules: "2026-12-11.1" },
  ],
  more: 0, asOf: "", atSource: { days: ["2026-12-10", "2026-12-11"], rows: [{ source: "sec-8k", n: 32, reasons: [{ code: "not-a-peer", label: "not a peer", n: 32 }] }] },
};

const data = vi.hoisted(() => ({ calls: [] as string[] }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => null }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: true, adminOnly: false };
    if (url.startsWith("/api/world/admin/gate")) return GATE;
    if (url.startsWith("/api/world/wire")) return { items: [], count: 0, filters: {}, sources: {}, note: "", asOf: "" };
    if (url.startsWith("/api/world/counts")) return COUNTS;
    if (url.endsWith("/impact")) throw new real.ApiError(404, { status: "not_found" } as never);
    if (url === "/api/world/stories/1") return { stories: [STORIES[0]], totals: TOTALS, note: "", asOf: "" };
    if (url === "/api/world/stories/3") return { stories: [DROPPED], totals: TOTALS, note: "", asOf: "" };
    if (url.startsWith("/api/world/stories?")) return { stories: STORIES, count: 2, total: 2, offset: 0, totals: TOTALS, note: "", asOf: "" };
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});
afterEach(() => { cleanup(); data.calls.length = 0; });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const wrap = (ui: React.ReactNode, path = "/world") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes><Route path="/world" element={ui} /><Route path="*" element={<i>elsewhere</i>} /></Routes></MemoryRouter>
  </QueryClientProvider>);

describe("task #646: what each story reaches", () => {
  it("the pure helpers: links, the why line, the reason and importance v2's parts", () => {
    expect(sectorHref({ code: "IN0401", href: "/sectors/finance" })).toBe("/sectors/finance");
    expect(sectorHref({ code: "IN0801" })).toBe("/world?reach=IN0801");
    expect(shareHref({ symbol: "M&M" })).toBe("/stocks/M%26M");
    expect(reachWhy(MARKET.sectors[0])).toBe("through the world driver US Fed decision");
    expect(reachWhy({ ...MARKET.sectors[0], via: "company", why: "Tata Steel Ltd" })).toBe("named company Tata Steel Ltd");
    expect(reachWhy({ ...MARKET.sectors[0], via: "event", why: "market move" })).toBe("through the event: market move");
    expect(reasonText(MARKET)).toBe("Driver US Fed decision → Financial Services; Information Technology");
    expect(reasonText({ reason: "dropped: a greeting" })).toBe("A greeting");
    expect(partsText(imp)).toBe("India reach 31.1 · Market move 20 · Coverage 15.1 · Recency 10 · Official market event 0 = 76.2 of 100");
    expect(partsText({ ...imp, parts: { official: 25, coverage: 20, india: 15, recency: 10 } })).toMatch(/^Official release 25 · Coverage 20 · India 15/);
    expect(IMPORTANCE_NOTE).toMatch(/moves a market and reaches an Indian sector or listed share/);
    expect(IMPORTANCE_NOTE).not.toMatch(/most impacted|best|buy|sell/i);
  });

  it("each feed row links three sectors and its shares, with '+N more'; a click on a link does not open the story", async () => {
    wrap(<WorldDeskPage />);
    const t = await screen.findByRole("table");
    const rows = within(t).getAllByRole("row").slice(1);
    const reach = within(rows[0]).getByRole("list", { name: "Indian sectors and shares this story reaches" });
    const links = within(reach).getAllByRole("link");
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Financial Services", "/sectors/finance"], ["Information Technology", "/world?reach=IN0801"], ["Oil, Gas & Consumable Fuels", "/world?reach=IN0301"],
      ["HDFCBANK", "/stocks/HDFCBANK"]]);
    expect(within(reach).getByText("+1 more")).toBeTruthy();
    expect(links[0].getAttribute("title")).toBe("through the world driver US Fed decision");
    expect(within(rows[1]).getAllByRole("link").map((a) => a.textContent)).toContain("Financial Services");
    expect(screen.getByText(IMPORTANCE_NOTE)).toBeTruthy();
  });

  it("the reading pane: 'Reaches in India' with every sector and share and why it is on the desk", async () => {
    wrap(<WorldDeskPage />, "/world?story=1");
    const h = await screen.findByRole("heading", { name: "Reaches in India" });
    const sec = h.closest("section") as HTMLElement;
    expect(within(sec).getAllByRole("link").map((a) => a.textContent)).toEqual([
      "Financial Services", "Information Technology", "Oil, Gas & Consumable Fuels", "Automobile and Auto Components", "HDFCBANK"]);
    expect(within(sec).getByText("HDFC Bank Ltd, Financial Services")).toBeTruthy();
    expect(within(sec).getAllByText("through the world driver US Fed decision")).toHaveLength(2);
    expect(within(sec).getByText(/Why it is on the desk/).parentElement?.textContent).toBe(
      "Why it is on the desk Driver US Fed decision → Financial Services; Information Technology.");
    fireEvent.click(within(sec).getByRole("link", { name: "HDFCBANK" }));
    expect(screen.getByTestId("where").textContent).toBe("/stocks/HDFCBANK");
  });

  it("a story the gate left out says so in its pane and links nothing", async () => {
    wrap(<WorldDeskPage />, "/world?story=3");
    const note = await screen.findByRole("note");
    expect(note.textContent).toBe("Not on the desk's feed A greeting, condolence or praise, no market event.");
    expect(screen.queryByRole("heading", { name: "Reaches in India" })).toBeNull();
  });
});

describe("task #646: Console > World sources > Not market-moving (last 48 h)", () => {
  it("keptLine and reasonOf", () => {
    expect(keptLine({ kept: 312, stories: 702, hours: 48 })).toBe("312 of 702 stories kept on the desk (44.4%), 390 left out, last 48 hours.");
    expect(keptLine({ kept: 0, stories: 0, hours: 48 })).toBe("No story was seen in the last 48 hours.");
    expect(reasonOf("dropped: a speech, no market event")).toBe("a speech, no market event");
  });

  it("lists the counts by source and reason, the newest left out with their reason, filters by a reason, and never links a bad address", async () => {
    wrap(<WorldGateAdmin />);
    expect(await screen.findByRole("status")).toHaveProperty("textContent", "312 of 702 stories kept on the desk (44.4%), 390 left out, last 48 hours.");
    expect(data.calls).toContain("/api/world/admin/gate?hours=48");
    const bySource = screen.getByRole("table", { name: "By the source that leads each story" });
    expect(within(bySource).getAllByRole("row").slice(1).map((r) => r.textContent)).toEqual(["google-news-rss244237", "sebi-rss09"]);
    expect(screen.getByText("sec-8k: 32")).toBeTruthy();
    const list = screen.getByRole("list");
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(within(list).getByRole("link", { name: "Appeal No. 7178 of 2026 filed by Babulal Sahu" }).getAttribute("href")).toBe("https://www.sebi.gov.in/x");
    expect(within(list).queryByRole("link", { name: /Taylor Swift/ })).toBeNull();               // javascript: is never a link
    expect(within(list).getByText("enforcement paperwork, no market event")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "enforcement paperwork" }));
    expect(within(screen.getByRole("list")).getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Newest left out · enforcement paperwork" })).toBeTruthy();
    expect(screen.getByText(/Rules 2026-12-11\.1\./)).toBeTruthy();
  });
});
