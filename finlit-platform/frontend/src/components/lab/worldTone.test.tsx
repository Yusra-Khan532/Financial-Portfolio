// @vitest-environment jsdom
// Trading Lab > Order Flow > Global > Market mood > World news tone (WorldTone.tsx, backend lab/gtone.py): GDELT's tone per topic against its
// own 90 days, article volume, a 90-day sparkline in ChartZoom with a hover card, the last day's headlines with outbound links, the method;
// it describes the measured tone and never says what markets do next.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TipLayer } from "./FlowTips";
import { ordinal, summaryLine, tn, toneLine, volumeWords, when, WorldTone, type ToneTopic, type WorldToneData } from "./WorldTone";

const days = Array.from({ length: 40 }, (_, i) => [`2026-10-${String((i % 30) + 1).padStart(2, "0")}`, -2 + (i % 10) * 0.2, 20 + i] as [string, number, number]);
const heads = Array.from({ length: 8 }, (_, i) => ({ title: `Oil headline ${i + 1}`, url: `https://news.example/${i + 1}`, domain: "news.example",
  seen: "2026-11-26T22:30+00:00", country: "United States", tone: i === 7 ? null : -4 + i }));
const topic = (o: Partial<ToneTopic> & { key: string; name: string; about: string; group: string }): ToneTopic => ({
  query: "q", day: { tone: -2.31, articles: 155, from: "2026-11-26T03:00Z", to: "2026-11-27T03:00Z", pct: 12 },
  week: { tone: -1.9, articles: 980, from: "2026-11-20T03:00Z", to: "2026-11-27T03:00Z", pct: 30, stretches: 83 },
  range: { days: 88, from: "2026-08-30", to: "2026-11-26", low: -3.4, high: -0.2, median: -1.6 },
  volume: { day: 155, medianDay: 96, ratio: 1.61, pct: 91 }, spark: days, chart: [[-5, 11], [-4, 16], [0, 19], [3, 6]], headlines: heads,
  at: { hours: "2026-11-27T03:15+00:00", days: "2026-11-27T03:16+00:00", headlines: "2026-11-27T03:15+00:00" }, errors: {}, missing: [], ...o });
const D: WorldToneData = {
  ready: true, at: "2026-11-27T03:30+00:00", asOf: "2026-11-27T09:00:00+05:30", source: "The GDELT Project, DOC 2.0 API (api.gdeltproject.org)",
  minArticles: 3, windowDays: 90, notes: [],
  groups: [{ key: "world", name: "World economy" }, { key: "markets", name: "Market topics" }, { key: "india", name: "India" }],
  topics: [
    topic({ key: "world", name: "World economy", about: "the world economy", group: "world", day: { tone: 0.4, articles: 40, from: "2026-11-26T03:00Z", to: "2026-11-27T03:00Z", pct: 85 } }),
    topic({ key: "oil", name: "Oil", about: "oil", group: "markets" }),
    topic({ key: "rbi", name: "RBI", about: "the RBI", group: "india", day: { tone: -0.5, articles: 30, from: null, to: null, pct: 50 }, headlines: [], errors: { arts: "GDELT asked for fewer requests (HTTP 429)" } }),
    topic({ key: "rupee", name: "Rupee", about: "the rupee", group: "india", day: { tone: null, articles: 0, from: null, to: null, pct: null }, spark: [],
      range: { days: 0, from: null, to: null, low: null, high: null, median: null }, volume: { day: 0, medianDay: null, ratio: null, pct: null },
      week: { tone: null, articles: 0, from: null, to: null, pct: null, stretches: 0 }, headlines: [], missing: ["the 90-day history has not loaded yet"] }),
  ],
};
const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const urls: string[] = [];
beforeEach(() => { urls.length = 0; vi.stubGlobal("fetch", vi.fn(async (u: string) => { urls.push(String(u)); return json(D); })); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const wrap = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><TipLayer><WorldTone /></TipLayer></MemoryRouter></QueryClientProvider>);
const settle = async () => { for (let i = 0; i < 5; i++) await act(async () => { await new Promise((r) => setTimeout(r, 20)); }); };
const point = (el: Element, x = 10) => { const e = new MouseEvent("pointermove", { bubbles: true, clientX: x, clientY: 10 }); Object.defineProperty(e, "pointerType", { value: "mouse" }); fireEvent(el, e); };
const BANNED = /\b(buy|sell|hold|target|best|top pick|recommended|forecast|likely|will rise|will fall|bullish|bearish|signal)s?\b/i;

describe("World news tone, the words", () => {
  it("formats tone, ordinals and GDELT's UTC times", () => {
    expect([tn(-2.314), tn(0.4), tn(0), tn(null)]).toEqual(["−2.31", "+0.40", "0.00", "—"]);
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 112].map(ordinal)).toEqual(["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "101st", "112th"]);
    expect(when("2026-11-26T03:00Z")).toBe("26 Nov 03:00 UTC"); expect(when("2026-09-01")).toBe("1 Sep"); expect(when(null)).toBe("—");
  });
  it("describes where the tone sits in its own 90 days, and says plainly when it cannot", () => {
    expect(toneLine(D.topics[1])).toBe("Articles about oil read more negative than usual: 12th percentile of 88 days.");
    expect(toneLine(D.topics[0])).toBe("Articles about the world economy read more positive than usual: 85th percentile of 88 days.");
    expect(toneLine(D.topics[2])).toBe("Articles about the RBI read within their usual range: 50th percentile of 88 days.");
    expect(toneLine(D.topics[3])).toBe("Articles about the rupee: the 90-day history has not loaded yet.");
    expect(volumeWords(1.61)).toBe("more articles than on a usual day"); expect(volumeWords(0.5)).toBe("fewer articles than on a usual day"); expect(volumeWords(1)).toBe("about as many articles as on a usual day");
    expect(summaryLine(D)).toBe("Last 24 hours, against each topic's own 90 days: 1 of 3 topics read more negative than usual, 1 more positive, 1 within their usual range");
  });
});

describe("World news tone, the section", () => {
  it("reads the Lab route and shows a card per topic, grouped, with the sparkline in ChartZoom", async () => {
    wrap(); await settle();
    expect(urls.some((u) => u.endsWith("/api/lab/mood/tone"))).toBe(true);
    expect(screen.getByRole("heading", { name: "World news tone" })).toBeTruthy();
    expect(screen.getAllByRole("article").map((a) => a.getAttribute("aria-label"))).toEqual(["World economy", "Oil", "RBI", "Rupee"]);
    expect(within(screen.getByRole("region", { name: "India" })).getAllByRole("article")).toHaveLength(2);
    const oil = screen.getByRole("article", { name: "Oil" });
    expect(oil.textContent).toContain("Articles about oil read more negative than usual: 12th percentile of 88 days.");
    expect(oil.textContent).toContain("−2.31"); expect(oil.textContent).toContain("1.6× a usual day");
    expect(within(oil).getByRole("img", { name: /Oil: daily tone, 1 Oct to/ }).closest(".cz")).toBeTruthy();
    expect(within(screen.getByRole("article", { name: "Rupee" })).queryByRole("img")).toBeNull();
    expect(screen.getByRole("article", { name: "Rupee" }).textContent).toContain("The 90-day line appears once the daily history has loaded.");
    expect(screen.getByRole("article", { name: "RBI" }).textContent).toContain("Headlines not read on the latest run: GDELT asked for fewer requests (HTTP 429).");
  });
  it("ranks the topics by percentile on one track, lowest first", async () => {
    wrap(); await settle();
    const rows = within(screen.getByRole("list", { name: /percentile in each topic's own 90 days/ })).getAllByRole("listitem");
    expect(rows.map((r) => r.querySelector("b")?.textContent)).toEqual(["Oil", "RBI", "World economy"]);
    expect((rows[0].querySelector(".pt") as HTMLElement).style.left).toBe("12%");
  });
  it("lists the headlines with their tone step and outbound links, five then the rest on request", async () => {
    wrap(); await settle();
    const list = screen.getByRole("list", { name: "Oil headlines" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
    const a = within(list).getAllByRole("link")[0];
    expect(a.getAttribute("href")).toBe("https://news.example/1"); expect(a.getAttribute("rel")).toBe("noopener noreferrer"); expect(a.getAttribute("target")).toBe("_blank");
    expect(within(list).getAllByRole("listitem")[0].textContent).toContain("−4");
    fireEvent.click(within(screen.getByRole("article", { name: "Oil" })).getByRole("button", { name: "Show 3 more" }));
    expect(within(screen.getByRole("list", { name: "Oil headlines" })).getAllByRole("listitem")).toHaveLength(8);
    point(within(screen.getByRole("list", { name: "Oil headlines" })).getAllByRole("listitem")[7]);
    expect(screen.getByRole("tooltip").textContent).toContain("Not among the articles GDELT's tone chart lists");
  });
  it("pointing at the sparkline shows that day's exact tone and count; at a card, every window", async () => {
    wrap(); await settle();
    const svg = within(screen.getByRole("article", { name: "Oil" })).getByRole("img", { name: /Oil: daily tone/ });
    svg.getBoundingClientRect = () => ({ left: 0, width: 390, top: 0, height: 72, right: 390, bottom: 72, x: 0, y: 0, toJSON: () => ({}) });
    point(svg, 0);
    let pop = screen.getByRole("tooltip");
    expect(pop.textContent).toContain("1 Oct (UTC day)"); expect(pop.textContent).toContain("−2.00"); expect(pop.textContent).toContain("20 English articles that day");
    expect(svg.querySelector("circle.dot")).toBeTruthy();
    point(within(screen.getByRole("article", { name: "Oil" })).getByText("Oil"));
    pop = screen.getByRole("tooltip");
    expect(pop.textContent).toContain("Last 24 hours"); expect(pop.textContent).toContain("26 Nov 03:00 UTC to 27 Nov 03:00 UTC");
    expect(pop.textContent).toContain("12th percentile of 88 days"); expect(pop.textContent).toContain("83 seven-day stretches");
    expect(pop.textContent).toContain("median day 96"); expect(pop.textContent).toContain("−3.40 to −0.20");
  });
  it("explains the method and what tone is not, and never reads as advice", async () => {
    wrap(); await settle();
    const how = screen.getByText("What GDELT's tone is, and what it is not").closest("details")!;
    expect(how.textContent).toContain("from −100 (extremely negative) to +100 (extremely positive)");
    expect(how.textContent).toContain("What it is not");
    expect(BANNED.test(document.body.textContent ?? "")).toBe(false);
    const src = readFileSync(join(process.cwd(), "src/components/lab/WorldTone.tsx"), "utf8");
    const strings = [...src.matchAll(/"([^"\n]*)"|`([^`\n]*)`|>([^<>{}\n]+)</g)].map((m) => m[1] ?? m[2] ?? m[3]);
    expect(strings.filter((s) => BANNED.test(s))).toEqual([]);
  });
  it("says so when nothing is stored yet", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ ...D, ready: false, topics: D.topics.map((t) => ({ ...t, day: { ...t.day, pct: null } })), notes: ["World news tone loads every hour from GDELT; nothing is stored yet."] })));
    wrap(); await settle();
    expect(screen.queryAllByRole("article")).toHaveLength(0);
    expect(screen.getByText("World news tone loads every hour from GDELT; nothing is stored yet.")).toBeTruthy();
  });
});
