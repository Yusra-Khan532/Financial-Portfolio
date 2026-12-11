// @vitest-environment jsdom
// Task #631 WS1 (UI/UX audit, 9 Dec 2026): "17,922px sources page". On live (10 Dec) /world/sources listed all 50 topics, each with its whole chain of
// sources: 15,132px at 1440 and 26,043px on a phone. Each area now shows its first two topics (live ones first) and a button for the rest; a search or
// a filter still shows every match. The sources here are made up for the test (example.com).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AREA_FIRST, WorldSourcesPage } from "./WorldSources";
import type { WorldSource, WorldTopic } from "../lib/world";

const S = (id: string, topic: string, live: boolean): WorldSource => ({ id, name: `Source ${id}`, kind: "official", uses: ["Official announcements"], region: "US",
  homepage: "https://example.com/", method: "RSS feed", refresh: "Every 5 minutes", delay: "On release", limits: "", attribution: "Source: Example.", note: "",
  part: 3, status: live ? "active" : "planned", health: live ? "ok" : "waiting", lastSuccess: null, newestItem: null, topic, priority: 1 } as WorldSource);
const official = Array.from({ length: 7 }, (_, i) => ({ id: `o${i}`, name: `Official topic ${String.fromCharCode(65 + i)}`, live: i >= 5 }));
const news = Array.from({ length: 3 }, (_, i) => ({ id: `n${i}`, name: `News topic ${i + 1}`, live: false }));
const TOPICS: WorldTopic[] = [
  ...official.map((t) => ({ id: t.id, name: t.name, line: "", area: "official", serving: null, sources: [`s-${t.id}`] })),
  ...news.map((t) => ({ id: t.id, name: t.name, line: "", area: "news", serving: null, sources: [`s-${t.id}`] })),
];
const ROWS = [...official, ...news].map((t) => S(`s-${t.id}`, t.id, t.live));
const AREAS = [{ id: "official", name: "Official announcements", line: "As they publish" }, { id: "news", name: "News coverage", line: "The press" }];
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async () => ({ sources: ROWS, count: ROWS.length, active: 2, topics: TOPICS, areas: AREAS, aiNote: "", disclaimer: "", asOf: "2026-12-07T00:00:00Z" }) };
});
afterEach(cleanup);
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
const show = (path = "/world/sources") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/world/sources" element={<WorldSourcesPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const area = (name: string) => screen.getByRole("heading", { level: 3, name }).closest("section")!;
const names = (sec: HTMLElement) => within(sec).queryAllByRole("heading", { level: 4 }).map((h) => h.textContent);

describe("task #631 WS1: the sources page shows each area's first topics, with a button for the rest", () => {
  it("an area of 7 shows its first 2, live ones first, then 'Show all 7 topics in …'; the button opens and closes the rest", async () => {
    show();
    const sec = area(await screen.findByRole("heading", { level: 3, name: "Official announcements" }).then((h) => h.textContent!));
    expect(AREA_FIRST).toBe(2);
    expect(names(sec)).toEqual(["Official topic F", "Official topic G"]);
    const more = within(sec).getByRole("button", { name: "Show all 7 topics in Official announcements" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(more);
    expect(names(sec)).toHaveLength(7);
    expect(more.getAttribute("aria-expanded")).toBe("true");
    expect(more.textContent).toBe("Show the first 2 only");
    fireEvent.click(more);
    expect(names(sec)).toHaveLength(2);
  });
  it("an area with one more than that (3) shows them all, with no button", async () => {
    show();
    await screen.findByRole("heading", { level: 3, name: "News coverage" });
    const sec = area("News coverage");
    expect(names(sec)).toHaveLength(3);
    expect(within(sec).queryByRole("button", { name: /^Show all/ })).toBeNull();
  });
  it("a search or a filter shows every match, with no button", async () => {
    show("/world/sources?q=Official");
    await screen.findByRole("heading", { level: 3, name: "Official announcements" });
    expect(names(area("Official announcements"))).toHaveLength(7);
    expect(screen.queryByRole("button", { name: /^Show all/ })).toBeNull();
  });
});
