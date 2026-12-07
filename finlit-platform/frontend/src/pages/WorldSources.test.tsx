// @vitest-environment jsdom
// Global Desk sources page (/world/sources): Part 0, rebuilt for task #572 (the owner, 7 Dec 2026: "plan a proper structure of the page ... more
// interactive ... more good to understand and see"). At a glance (four tiles that filter), how the desk reads the world (three steps), the coverage
// map (areas x regions; a square filters), the explorer by topic (each topic's backup chain; a source opens in place) or as a sortable table, the
// filters kept in the address, one set of plain states with a legend, and the notes. The sources here are made up for the test (example.com).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldSourcesPage } from "./WorldSources";
import { STATES, agoText, bandOf, coverage, filterSources, healthText, sourceMatches, stateOf, topicsOf, useCounts, type WorldSource, type WorldTopic } from "../lib/world";

const MIN = 60_000;
const ago = (m: number) => new Date(Date.now() - m * MIN).toISOString();
const S = (o: Partial<WorldSource>): WorldSource => ({ id: "a", name: "Central bank press releases", kind: "official", uses: ["Official announcements"], region: "US",
  homepage: "https://example.com/", method: "RSS feed", refresh: "Every 5 minutes", delay: "On release", limits: "Posts a few items a week.",
  attribution: "Source: Example Central Bank.", note: "Rate decisions and statements for the breaking strip.", part: 3, status: "planned", health: "waiting",
  lastSuccess: null, newestItem: null, ...o });
const ROWS: WorldSource[] = [
  S({ id: "y1", name: "Bond yields file", uses: ["Interest-rate expectations"], method: "Data file (CSV)", refresh: "Every 6 hours", delay: "Daily",
    attribution: "Source: Example Reserve.", note: "Two-year and ten-year yields.", status: "active", health: "ok", inUse: true, lastSuccess: ago(12), topic: "rates-x", priority: 1 }),
  S({ id: "y2", name: "Yield curve backup", uses: ["Interest-rate expectations"], status: "active", health: "ok", lastSuccess: ago(30), topic: "rates-x", priority: 2,
    note: "The full curve, standing in for the yields file." }),
  S({ id: "a", topic: "wire-x", priority: 1 }),
  S({ id: "n", name: "London business press", kind: "media", uses: ["News coverage"], region: "UK", note: "World headlines.", topic: "news-x", priority: 1 }),
];
const TOPICS: WorldTopic[] = [
  { id: "wire-x", name: "Central bank announcements", line: "Decisions and statements", area: "official", serving: null, sources: ["a"] },
  { id: "news-x", name: "World press", line: "World and business headlines", area: "news", serving: null, sources: ["n"] },
  { id: "rates-x", name: "Two-year and ten-year yields", line: "Government bond yields", area: "rates", serving: "y1", sources: ["y1", "y2"] },
];
const AREAS = [{ id: "official", name: "Official announcements", line: "As they publish" }, { id: "news", name: "News coverage", line: "The press" },
  { id: "rates", name: "Interest rates", line: "Bond yields" }];
const AI = "Rules and FinLit's own data come first.";
const DISC = "Information only, not investment advice.";
const data = vi.hoisted(() => ({ fail: false }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async () => {
    if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
    return { sources: ROWS, count: 4, active: 2, topics: TOPICS, areas: AREAS, aiNote: AI, disclaimer: DISC, asOf: "2026-12-07T00:00:00Z" };
  } };
});
afterEach(() => { cleanup(); data.fail = false; });
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };

function Where() { const l = useLocation(); return <i data-testid="where">{l.search}</i>; }
const show = (path = "/world/sources") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes><Route path="/world/sources" element={<WorldSourcesPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;
const topicCard = (name: string) => screen.getByRole("heading", { level: 4, name }).closest("li")!;

describe("Global Desk sources page (task #572 structure)", () => {
  it("opens with the four tiles, the last read, the three steps and the legend", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Global Desk sources" })).toBeTruthy();
    const tiles = within(await screen.findByRole("region", { name: "At a glance" }));
    expect(tiles.getByRole("button", { name: /^Live now: 2 sources FinLit reads today/ }).textContent).toBe("2Live nowsources FinLit reads today");
    expect(tiles.getByRole("button", { name: /^Coming: 2 sources/ }).textContent).toBe("2Comingarrive as the desk is built");
    expect(tiles.getByRole("button", { name: /^3 topics, 1 read today/ })).toBeTruthy();
    expect(tiles.getByRole("button", { name: /^2 regions covered/ })).toBeTruthy();       // three sources in the US, one in the UK (Europe)
    expect(screen.getByText(/^Last read 12 min ago: Bond yields file$/)).toBeTruthy();
    const how = within(screen.getByRole("region", { name: "How the Global Desk reads the world" }));
    expect(how.getAllByRole("listitem").map((li) => li.querySelector("b")!.textContent)).toEqual(["Read", "Check", "Show"]);
    const legend = within(screen.getByRole("region", { name: "What the states mean" }));
    expect(legend.getAllByRole("listitem").map((li) => li.querySelector(".wd-pill")!.textContent)).toEqual(
      ["Serving now", "Standing by", "Read today", "Behind schedule", "Not answering", "Paused", "Coming"]);
  });

  it("groups topics under their areas, live topics first, each with its backup chain; a source opens in place", async () => {
    show();
    await screen.findByRole("heading", { level: 4, name: "Two-year and ten-year yields" });
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["Official announcements", "News coverage", "Interest rates"]);
    const card = within(topicCard("Two-year and ten-year yields"));
    expect(card.getByText(/^Read from/).textContent).toBe("Read from Bond yields file · last read 12 min ago");
    expect(card.getByText("Live")).toBeTruthy();
    const links = card.getAllByRole("button");
    expect(links.map((b) => b.querySelector(".wd-link-role")!.textContent)).toEqual(["First choice", "Backup 1"]);
    expect(links.map((b) => b.querySelector(".wd-pill")!.textContent)).toEqual(["Serving now", "Standing by"]);
    expect(links[0].getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(links[0]);
    expect(links[0].getAttribute("aria-expanded")).toBe("true");
    const det = within(document.getElementById(links[0].getAttribute("aria-controls")!)!);
    expect(det.getByText("Two-year and ten-year yields.")).toBeTruthy();
    expect(det.getByText("Source: Example Reserve.")).toBeTruthy();
    expect(det.getByText("Every 6 hours · Daily")).toBeTruthy();
    expect(det.getByText("12 min ago")).toBeTruthy();
    expect(det.getByRole("link", { name: "Visit Bond yields file ↗" }).getAttribute("target")).toBe("_blank");
    fireEvent.click(links[0]);
    expect(links[0].getAttribute("aria-expanded")).toBe("false");
    const coming = within(topicCard("Central bank announcements"));
    expect(coming.getByText("Arrives as the Global Desk is built, part by part.")).toBeTruthy();
    expect(coming.getByText("Coming", { selector: ".wd-topic-head .wd-pill" })).toBeTruthy();
    expect(coming.getByRole("button").querySelector(".wd-link-role")!.textContent).toBe("Source");
  });

  it("the coverage map counts sources by area and region; a square filters the list and goes into the address", async () => {
    show();
    const map = within(await screen.findByRole("region", { name: "Coverage map" }));
    expect(map.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Area", "India", "US", "Europe", "Asia", "Global"]);
    const sq = map.getByRole("button", { name: "Interest rates, United States: 2 sources, 2 read today" });
    expect(sq.textContent).toBe("22 live");
    expect(map.getByRole("button", { name: "News coverage, Europe: 1 source, 0 read today" }).textContent).toBe("1coming");
    expect(map.getByLabelText("Official announcements, India: no source").textContent).toBe("–");
    fireEvent.click(sq);
    expect(where()).toBe("?area=rates&region=us");
    expect(sq.getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(/topic.*source/, { selector: ".wd-count" }).textContent).toBe("1 topic · 2 sources of 4");
    expect(screen.queryByRole("heading", { level: 4, name: "World press" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Remove the area filter: Interest rates" }));
    expect(where()).toBe("?region=us");
    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect(where()).toBe("");
  });

  it("filters by state (a tile or the switch), region, area and a search word, and says when nothing matches", async () => {
    show();
    await screen.findByRole("heading", { level: 4, name: "World press" });
    fireEvent.click(screen.getByRole("button", { name: /^Live now: 2 sources/ }));
    expect(where()).toBe("?state=live");
    expect(screen.queryByRole("heading", { level: 4, name: "World press" })).toBeNull();
    expect(within(screen.getByRole("group", { name: "State" })).getByRole("button", { name: "Live now" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(screen.getByRole("group", { name: "State" })).getByRole("button", { name: "Coming" }));
    expect(screen.getByRole("heading", { level: 4, name: "World press" })).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox", { name: "Region" }), { target: { value: "eu" } });
    expect(where()).toBe("?state=coming&region=eu");
    expect(screen.queryByRole("heading", { level: 4, name: "Central bank announcements" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "press" } });   // a topic's name counts for the search
    expect(screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent)).toEqual(["Central bank announcements", "World press"]);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzz" } });
    expect(screen.getByText("No source matches these filters. Remove one above, or choose Clear all.")).toBeTruthy();
  });

  it("the table lists every source, sorts by a column and opens a row", async () => {
    show("/world/sources?view=table");
    const table = await screen.findByRole("table", { name: /Every source/ });
    const names = () => [...table.querySelectorAll("tbody .wd-row-b")].map((b) => b.textContent);
    expect(names()).toEqual(["Bond yields file", "Yield curve backup", "Central bank press releases", "London business press"]);   // by state: serving, standing by, coming
    fireEvent.click(within(table).getByRole("button", { name: /^Source/ }));
    expect(names()).toEqual(["Bond yields file", "Central bank press releases", "London business press", "Yield curve backup"]);
    expect(within(table).getByRole("columnheader", { name: /^Source/ }).getAttribute("aria-sort")).toBe("ascending");
    fireEvent.click(within(table).getByRole("button", { name: /^Source/ }));
    expect(names()[0]).toBe("Yield curve backup");
    const row = within(table).getByRole("button", { name: "London business press" });
    fireEvent.click(row);
    expect(row.getAttribute("aria-expanded")).toBe("true");
    expect(within(document.getElementById(row.getAttribute("aria-controls")!)!).getByText("World press", { selector: "dd" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "By topic" }));
    expect(where()).toBe("");
  });

  it("shows the AI note, the Report a problem address and the disclaimer", async () => {
    show();
    expect(await screen.findByText(AI)).toBeTruthy();
    const mail = screen.getByRole("link", { name: "contact@finlitventures.com" });
    expect(mail.getAttribute("href")).toBe("mailto:contact@finlitventures.com?subject=Global%20Desk%3A%20report%20a%20problem");
    expect(screen.getByText(DISC)).toBeTruthy();
  });

  it("says plainly when the list cannot be loaded", async () => {
    data.fail = true;
    show();
    expect((await screen.findByRole("alert")).textContent).toBe("The list of sources could not be loaded. Please try again shortly.");
  });
});

describe("lib/world helpers (task #572)", () => {
  it("one set of plain states", () => {
    expect(stateOf({ status: "active", health: "ok", inUse: true })).toBe("serving");
    expect(stateOf({ status: "active", health: "stale", inUse: true })).toBe("serving");
    expect(stateOf({ status: "active", health: "ok" })).toBe("standby");
    expect(stateOf({ status: "active", health: "waiting" })).toBe("today");
    expect(stateOf({ status: "active", health: "stale" })).toBe("stale");
    expect(stateOf({ status: "active", health: "failing" })).toBe("failing");
    expect(stateOf({ status: "active", health: "off" })).toBe("off");
    expect(stateOf({ status: "planned", health: "ok", inUse: true })).toBe("coming");
    expect(Object.values(STATES).map((s) => s.label)).toEqual(["Serving now", "Standing by", "Read today", "Behind schedule", "Not answering", "Paused", "Coming"]);
    expect(healthText({ health: "ok", status: "active" }).label).toBe("Working");   // the Console's words stay
  });
  it("regions, times, filters and the map's counts", () => {
    expect([bandOf("IN"), bandOf("US"), bandOf("UK"), bandOf("JP"), bandOf("QA"), bandOf("GLOBAL")]).toEqual(["in", "us", "eu", "asia", "global", "global"]);
    const now = Date.parse("2026-12-07T12:00:00Z");
    expect(agoText("2026-12-07T11:59:30Z", now)).toBe("just now");
    expect(agoText("2026-12-07T11:48:00Z", now)).toBe("12 min ago");
    expect(agoText("2026-12-07T09:00:00Z", now)).toBe("3 h ago");
    expect(agoText("2026-12-04T12:00:00Z", now)).toBe("3 days ago");
    expect(agoText(null)).toBe("");
    const t = new Map(TOPICS.flatMap((x) => x.sources.map((id) => [id, x] as const)));
    const f = { state: "" as const, band: "" as const, area: "", q: "" };
    expect(ROWS.filter((s) => sourceMatches(s, t.get(s.id), { ...f, q: "ten-year" })).map((s) => s.id)).toEqual(["y1", "y2"]);   // the topic's name
    expect(ROWS.filter((s) => sourceMatches(s, t.get(s.id), { ...f, area: "news" })).map((s) => s.id)).toEqual(["n"]);
    const c = coverage(ROWS, t);
    expect(c.get("rates|us")).toEqual({ all: 2, live: 2 });
    expect(c.get("news|eu")).toEqual({ all: 1, live: 0 });
    expect(topicsOf(undefined)).toEqual([]);
    expect(topicsOf({ sources: [ROWS[0]], count: 1, active: 1, aiNote: "", disclaimer: "", asOf: "" })[0]).toMatchObject({ id: "y1", serving: "y1", sources: ["y1"] });   // an older answer
    expect(useCounts(ROWS)[0]).toEqual(["Interest-rate expectations", 2]);
    expect(filterSources(ROWS, "", "london").map((x) => x.id)).toEqual(["n"]);
  });
  it("the page is routed, its styles stay scoped (wd-), and the site's centred cells do not win in the map and the table", () => {
    const app = readFileSync(join(__dirname, "../App.tsx"), "utf8");
    expect(app).toMatch(/<Route path="world\/sources" element=\{<WorldSourcesPage \/>\} \/>/);
    const css = readFileSync(join(__dirname, "../styles/world.css"), "utf8");
    for (const sel of css.match(/^\.[a-z][\w-]*/gm) || []) expect(sel.startsWith(".wd")).toBe(true);
    expect(css).toMatch(/\.wd-map-t tbody th \{ text-align: left !important; white-space: normal;/);
    expect(css).toMatch(/\.wd-table th, \.wd-table td \{ text-align: left !important; white-space: normal; \}/);
    // states never by colour alone: each tone draws its dot in a different shape
    for (const tone of ["ok2", "info", "warn", "bad", "idle"]) expect(css).toMatch(new RegExp(`\\.wd-t-${tone} i \\{`));
  });
});
