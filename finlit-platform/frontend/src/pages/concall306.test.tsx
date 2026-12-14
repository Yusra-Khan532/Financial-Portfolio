// @vitest-environment jsdom
// Task #306 (developer file 16, the compact Concall Monitor): "Show more" adds the next 30 by offset and never asks past the server's cap of 60 (it asked
// for limit=90, got 422 and the list disappeared); the Has, Quarter and Type filters and Sort go to the server; the dropdowns show the server's counts;
// the filters on show as chips with Clear all; the count line; the calls grouped by day ("Today · …", "Fri, 20 Nov · 2 calls"); A–Z shows the date in
// the row; the Portfolio / Watchlist tags. Task #714 (the "Deck wall" pack) keeps every one of these and draws them its way: cards in place of rows,
// the pills (with the server's counts) in place of the drop-downs, "Showing the newest 30 of 75" in place of the count line, Sort as three segments.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Call, CallList } from "../lib/concalls";
import { dayLabel } from "../lib/concalls";

const st = vi.hoisted(() => ({ asked: [] as string[] }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u" }, plan: "silver" }), limitsFor: () => ({ watchlist_symbols: 30 }) }));

const day = (i: number) => `2026-11-${String(20 - Math.floor(i / 10)).padStart(2, "0")}`;
const mk = (i: number): Call => ({ id: `C${i}|${day(i)}`, symbol: `C${String(i).padStart(3, "0")}`, name: `Company ${String(i).padStart(3, "0")}`, date: day(i), time: "16:00",
  timeLabel: "04:00 PM", dateNote: null, timeNote: null, kind: "Earnings call", quarter: i % 2 ? "Q2 FY27" : null, upcoming: false, schedule: null,
  listen: i % 3 ? { why: "No recording link filed with the exchange for this call." } : { audio: "https://x.in/a.mp3" },
  transcript: { why: "Not filed yet." }, ppt: i % 3 ? { why: "No investor presentation filed with this call." } : { doc: { link: "https://x.in/p.pdf", title: "Presentation", filed: "2026-11-20", pages: 3 } }, summary: { why: "Neither is filed yet." },
  mine: i === 0 ? "portfolio" : i === 1 ? "watchlist" : null });
const ALL = Array.from({ length: 75 }, (_, i) => mk(i));
const FACETS = { scope: { all: 75, portfolio: 1, watchlist: 2 }, has: { listen: 0, transcript: 0, ppt: 25, summary: 0 },
  quarter: [{ v: "Q2 FY27", n: 37 }, { v: "none", n: 38 }], kind: [{ v: "Earnings call", n: 75 }] };
const page = (u: URL): CallList => {
  const off = +(u.searchParams.get("offset") || 0), lim = +(u.searchParams.get("limit") || 30);
  let rows = ALL;
  if (u.searchParams.get("has") === "ppt") rows = rows.filter((c) => !!c.ppt.doc);   // task #339: Presentation in place of Recording
  if (u.searchParams.get("sort") === "az") rows = [...rows].sort((a, b) => a.name.localeCompare(b.name));
  const days: Record<string, number> = {};
  rows.forEach((c) => { days[c.date!] = (days[c.date!] || 0) + 1; });
  return { items: rows.slice(off, off + lim), total: rows.length, offset: off, counts: { latest: 75, upcoming: 0 }, scope: "all", tab: "latest", readAt: null,
    source: "The company's own filings with NSE", disclaimer: "Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice.",
    scopeNote: null, signIn: false, facets: FACETS, have: { listen: 0, transcript: 0, ppt: rows.filter((c) => !!c.ppt.doc).length, summary: 0 }, days };
};

beforeEach(() => {
  st.asked = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const u = new URL(String(url), "https://finlitventures.com");
    st.asked.push(u.pathname + u.search);
    if (+(u.searchParams.get("limit") || 30) > 60) return new Response(JSON.stringify({ detail: "limit" }), { status: 422 });
    return new Response(JSON.stringify(page(u)));
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

import { ConcallMonitorPage } from "./ConcallMonitor";
const open = (path = "/concalls") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><ConcallMonitorPage /></MemoryRouter></QueryClientProvider>);
const rows = () => document.querySelectorAll(".cdw-grid .cdw-deck").length;
const card = (name: string) => [...document.querySelectorAll<HTMLElement>(".cdw-grid .cdw-deck")].find((c) => c.querySelector(".cdw-name")?.textContent === name)!;
const bar = () => screen.getByRole("group", { name: "Filter calls" });
const pills = () => [...bar().querySelectorAll(".cdw-pill")].map((b) => b.textContent);

describe("task #306: the compact Concall Monitor (task #714: the Deck wall)", () => {
  it("Show more adds the next 30 by offset, twice and more, and never asks past the cap of 60", async () => {
    open();
    await screen.findByText("Company 000");
    await waitFor(() => expect(rows()).toBe(30));
    fireEvent.click(screen.getByRole("button", { name: "Show more · 45 older calls" }));
    await waitFor(() => expect(rows()).toBe(60));
    fireEvent.click(screen.getByRole("button", { name: "Show more · 15 older calls" }));      // the second Show more: the list used to disappear here
    await waitFor(() => expect(rows()).toBe(75));
    expect(screen.queryByRole("button", { name: /Show more/ })).toBeNull();
    expect(card("Company 074")).toBeTruthy();                                                 // every call can be reached
    const asked = st.asked.filter((u) => u.startsWith("/api/concalls?") && !u.includes("has=ppt%2Csummary"));
    expect(asked.map((u) => new URL(u, "https://x").searchParams.get("offset"))).toEqual(["0", "30", "60"]);
    expect(st.asked.filter((u) => u.startsWith("/api/concalls?")).every((u) => +(new URL(u, "https://x").searchParams.get("limit") || 0) <= 60)).toBe(true);
  });

  it("groups the calls by day with each day's count, and names today, yesterday and tomorrow", async () => {
    open();
    await waitFor(() => expect(rows()).toBe(30));
    expect([...document.querySelectorAll(".cdw-day")].map((h) => [h.querySelector("h3")!.textContent, h.querySelector(".cdw-hint")!.textContent]))
      .toEqual([["Fri, 20 Nov", "10 calls"], ["Thu, 19 Nov", "10 calls"], ["Wed, 18 Nov", "10 calls"]]);
    const now = new Date(2026, 10, 22, 10);
    expect(dayLabel("2026-11-22", now)).toBe("Today · Sun, 22 Nov");
    expect(dayLabel("2026-11-21", now)).toBe("Yesterday · Sat, 21 Nov");
    expect(dayLabel("2026-11-23", now)).toBe("Tomorrow · Mon, 23 Nov");
    expect(dayLabel(null, now)).toBe("Date not stated in the filings");
  });

  it("how many are shown, and the Has deck / AI summary pills with their counts send the filter to the server; Clear all", async () => {
    open();
    await waitFor(() => expect(rows()).toBe(30));
    expect(document.querySelector(".cdw-sechead__left .cdw-hint")!.textContent).toBe("Showing the newest 30 of 75");
    expect(pills().slice(3, 5)).toEqual(["Has deck25", "AI summary0"]);                        // task #339: no Recording or Transcript
    expect(screen.queryByText(/Recording|Transcript/)).toBeNull();
    expect((within(bar()).getByRole("button", { name: /^AI summary/ }) as HTMLButtonElement).disabled).toBe(true);   // it would leave no call
    fireEvent.click(within(bar()).getByRole("button", { name: /^Has deck/ }));
    await waitFor(() => expect(st.asked.some((u) => u.includes("has=ppt") && !u.includes("summary"))).toBe(true));
    await waitFor(() => expect(document.querySelector(".cdw-sechead__left .cdw-hint")!.textContent).toBe("Showing the newest 25 of 25 that match"));
    fireEvent.click(within(bar()).getByRole("button", { name: "Clear all" }));
    await waitFor(() => expect(within(bar()).queryByRole("button", { name: "Clear all" })).toBeNull());
  });

  it("Companies, Quarter and Type show the server's counts; Quarter can pick 'Not stated'", async () => {
    open();
    await waitFor(() => expect(rows()).toBe(30));
    expect(pills()).toEqual(["All75", "Earnings75", "Investor0", "Has deck25", "AI summary0", "Time stated30", "Any quarter", "Q2 FY27", "Not stated", "All companies75", "My portfolio1", "My watchlist2"]);
    fireEvent.click(within(bar()).getByRole("button", { name: "Not stated" }));
    await waitFor(() => expect(st.asked.some((u) => u.includes("quarter=none"))).toBe(true));
    fireEvent.click(within(bar()).getByRole("button", { name: /^My watchlist/ }));
    await waitFor(() => expect(st.asked.some((u) => u.includes("scope=watchlist"))).toBe(true));
  });

  it("Sort: Company A–Z asks the server and shows the date on each card instead of day headings", async () => {
    open();
    await waitFor(() => expect(rows()).toBe(30));
    const sort = screen.getByRole("group", { name: "Sort" });
    expect(within(sort).getAllByRole("button").map((o) => o.textContent)).toEqual(["Newest first", "Oldest first", "Company A–Z"]);
    fireEvent.click(within(sort).getByRole("button", { name: "Company A–Z" }));
    await waitFor(() => expect(st.asked.some((u) => u.includes("sort=az"))).toBe(true));
    await waitFor(() => expect(document.querySelectorAll(".cdw-day").length).toBe(0));
    expect(card("Company 000").querySelector(".cdw-meta")!.textContent).toBe("C000 · 20 Nov 2026 · 4:00 pm IST");
  });

  it("the Portfolio and Watchlist tags; the stylesheet keeps to the pack (4, 3, 2 and 1 columns)", async () => {
    open();
    await waitFor(() => expect(rows()).toBe(30));
    expect(card("Company 000").querySelector(".cdw-tag--mine")!.textContent).toBe("Portfolio");
    expect(card("Company 001").querySelector(".cdw-tag--mine")!.textContent).toBe("Watchlist");
    expect(card("Company 002").querySelector(".cdw-tag--mine")).toBeNull();
    const css = readFileSync(join(__dirname, "..", "concallMonitor", "deckwall.css"), "utf8");
    expect(css).toMatch(/\.cdw \.cdw-grid \{ display: grid; grid-template-columns: repeat\(4, minmax\(0, 1fr\)\); gap: 16px;/);
    expect(css).toMatch(/@media \(max-width: 1280px\) \{ \.cdw \.cdw-grid \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); \}/);
    expect(css).toMatch(/@media \(max-width: 1100px\) \{\n  \.cdw \.cdw-grid \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
    expect(css).toMatch(/@media \(max-width: 720px\) \{\n  \.cdw \.cdw-grid \{ grid-template-columns: minmax\(0, 1fr\); \}[\s\S]*\.cdw \.cdw-filters \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
});
