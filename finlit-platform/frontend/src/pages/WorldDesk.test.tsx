// @vitest-environment jsdom
// Global Desk Part 6 (docs/WORLD.md D69-D72, task #591): the desk (/world) and the story page (/world/story/:id). The table ranked for India with
// its five columns, the "Updated HH:MM IST" line and the held-back counter, the breaking strip, the region tabs with counts, the filter chips kept in
// the address, the reading pane (summary first, then the lead headline and "Read at", the official release, the outlets and the timeline), the keys,
// the phone sheet, the watchlist chip that needs a sign-in, the "not open yet" card for members, the story page, and Part 10's card in the pane.
// The stories here are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldDeskPage } from "./WorldDesk";
import { WorldStoryPage } from "./WorldStory";
import type { DeskStory, DeskReport } from "../lib/worldDesk";

const imp = (score: number, level: "high" | "medium" | "low", label: string) => ({ score, level, label, parts: { official: 25, coverage: 20, india: 15, recency: score - 60 } });
const story = (o: Partial<DeskStory>): DeskStory => ({
  id: 1, title: "RBI keeps the repo rate at 6.5%", lead: { url: "https://rbi.example/press/1", outlet: "Reserve Bank of India", kind: "official", kindLabel: "Press release",
    credit: "Reserve Bank of India", publishedAt: "2032-03-10T05:30:00Z", language: "en", translation: null },
  summary: { text: "The Reserve Bank of India left its policy rate unchanged.", label: "AI-assisted · Not reviewed" }, facts: "Reported by 4 outlets.", outlets: 4, items: 5,
  outletsText: "4 outlets · First reported 10:30 IST", firstSeen: "2032-03-10T05:00:00Z", lastSeen: "2032-03-10T05:30:00Z", firstSeenText: "10:30 IST", official: true,
  officialSource: "Reserve Bank of India", hiddenTips: 1, hiddenText: "1 tip headline held back", languages: ["en"], region: "south_asia", status: "open", version: 2,
  entities: [{ id: "rbi", name: "Reserve Bank of India", kind: "central_bank" }], importance: imp(82, "high", "High"), driver: { code: "rbi-policy", name: "RBI policy" },
  drivers: [{ code: "rbi-policy", name: "RBI policy" }], sectors: [{ code: "FIN", name: "Financial Services" }], countries: ["IN"], tabs: ["world", "india"], markets: ["rates"],
  corporate: [], outletNames: ["Reserve Bank of India", "Example Wire"], lastSeenText: "11:00 IST", lastSeenFull: "11:00 IST, 10 Mar 2032", ...o });
const STORIES = [
  story({}),
  story({ id: 2, title: "Fed holds rates steady", official: false, summary: null, facts: "Reported by 5 outlets.", outlets: 5, hiddenTips: 0, hiddenText: null,
    lead: { url: "https://news.example/fed", outlet: "Example Wire", kind: "media", kindLabel: "Report", credit: "Example Wire", publishedAt: "2032-03-10T04:00:00Z", language: "en", translation: null },
    entities: [{ id: "fed", name: "Federal Reserve", kind: "central_bank" }], importance: imp(61, "high", "High"), driver: { code: "us-rates", name: "US interest rates" },
    drivers: [{ code: "us-rates", name: "US interest rates" }], sectors: [], countries: ["US"], tabs: ["world", "us"] }),
  story({ id: 3, title: "Boj review next week", official: false, summary: null, outlets: 1, importance: imp(20, "low", "Low"), driver: null, drivers: [], sectors: [],
    entities: [], lead: { url: "javascript:alert(1)", outlet: "Example Tokyo", kind: "media", kindLabel: "Report", credit: "", publishedAt: "2032-03-08T04:00:00Z", language: "ja", translation: "BoJ review next week" } }),
];
const REPORTS: DeskReport[] = [
  { id: 11, title: "Monetary Policy Statement, 2031-32", url: "https://rbi.example/press/1", outlet: "Reserve Bank of India", kind: "official", kindLabel: "Press release",
    credit: "Reserve Bank of India", publishedAt: "2032-03-10T05:00:00Z", when: "10:30 IST", language: "en", translation: null, how: null, detail: ["Agency: Reserve Bank of India"] },
  { id: 12, title: "RBI holds rates as expected", url: "https://news.example/rbi", outlet: "Example Wire", kind: "media", kindLabel: "Report", credit: "Example Wire",
    publishedAt: "2032-03-10T05:30:00Z", when: "11:00 IST", language: "en", translation: null, how: null },
];
const ONE = { ...STORIES[0], reports: REPORTS, timeline: { steps: [
  { at: "2032-03-10T05:00:00Z", when: "10:30 IST, 10 Mar", text: "First reported by Reserve Bank of India (official release)", outlet: "Reserve Bank of India", kind: "official", outlets: 1, reportId: 11 },
  { at: "2032-03-10T05:30:00Z", when: "11:00 IST, 10 Mar", text: "Example Wire reports it (2 outlets)", outlet: "Example Wire", kind: "media", outlets: 2, reportId: 12 }], more: 0, moreText: null } };
const TOTALS = { open: 3, mediaItems24h: 9, outlets24h: 4, heldBack24h: 2, heldBackText: "2 tip headlines held back in the last 24 hours", updated: "2032-03-10T05:50:00Z",
  updatedText: "Updated 11:20 IST" };
const chip = (id: string, label: string, n: number) => ({ id, label, n });
const COUNTS = { total: 3, tabs: [chip("world", "World", 3), chip("us", "US", 1), chip("india", "India", 1), chip("china", "China", 0)],
  markets: [chip("rates", "Rates and bonds", 2)], corporate: [chip("results", "Results", 0)], countries: [{ code: "IN", name: "India", n: 1 }, { code: "US", name: "United States", n: 1 }],
  top20: 2, outlets: [{ name: "Example Wire", n: 2 }], drivers: [{ code: "rbi-policy", name: "RBI policy", n: 1 }, { code: "us-rates", name: "US interest rates", n: 1 }],
  sectors: [{ code: "FIN", name: "Financial Services", n: 1 }], importance: [chip("high", "High", 2), chip("medium", "Medium and above", 2)], official: 1,
  languages: [{ code: "en", name: "English", n: 2 }, { code: "ja", name: "Japanese", n: 1 }], top20Codes: ["US", "IN"], totals: TOTALS, asOf: "2032-03-10T06:00:00Z" };
const WIRE = { items: [
  { id: 501, title: "Monetary Policy Statement, 2031-32", url: "https://rbi.example/press/1", kind: "official", kindLabel: "Press release",
    source: { id: "rbi", name: "Reserve Bank of India", credit: "", region: "south_asia" }, publishedAt: "2032-03-10T05:00:00Z", dateOnly: false, when: "10:30 IST", storyId: 1,
    summary: null, facts: "", entities: [] },
  { id: 502, title: "SEC adopts a rule", url: "https://sec.example/r", kind: "official", kindLabel: "Rule", source: { id: "sec", name: "SEC", credit: "", region: "us" },
    publishedAt: "2032-03-10T04:00:00Z", dateOnly: true, when: "10 Mar", storyId: null, summary: null, facts: "", entities: [] }],
  count: 2, filters: {}, sources: {}, note: "", asOf: "" };

// Part 10's card in the pane's slot (components/world/ImpactCard.tsx): a story with no India link, as the route answers it
const IMPACT = { storyId: 1, title: "How this reaches India", state: "none", drivers: [], signedIn: false, companiesNote: "", caveats: [],
  noLink: { title: "No India link found", why: "None of the driver rules matched this story's words or names." },
  disclaimer: "Information only, not investment advice.", asOf: { taggedAt: "2032-03-10T05:00:00Z", rules: "1", library: "1" } };
const data = vi.hoisted(() => ({ closed: false, adminOnly: false, user: null as null | { id: number }, calls: [] as string[] }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => (data.user ? { user: data.user } : null) }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: !data.closed, adminOnly: data.adminOnly };
    if (data.closed) throw new real.ApiError(403, { status: "desk_closed", detail: "closed" } as never);
    if (url.startsWith("/api/world/wire")) return WIRE;
    if (url.startsWith("/api/world/counts")) return COUNTS;
    if (url === "/api/world/stories/1/impact") return IMPACT;
    if (url === "/api/world/stories/1") return { stories: [ONE], totals: TOTALS, note: "", asOf: "" };
    if (url.startsWith("/api/world/stories?")) {
      const q = new URLSearchParams(url.split("?")[1]);
      const s = q.get("tab") === "us" ? [STORIES[1]] : q.get("official") ? [STORIES[0]] : STORIES;
      return { stories: s, count: s.length, total: s.length, offset: 0, totals: TOTALS, note: "Each report links to its outlet.", asOf: "" };
    }
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});
afterEach(() => { cleanup(); data.closed = false; data.adminOnly = false; data.user = null; data.calls.length = 0; vi.unstubAllGlobals(); });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const show = (path = "/world") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes>
      <Route path="/world" element={<WorldDeskPage />} /><Route path="/world/story/:id" element={<WorldStoryPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;
const table = async () => screen.findByRole("table");
const key = (k: string, o: Partial<KeyboardEventInit> = {}) => fireEvent.keyDown(window, { key: k, ...o });

describe("the Global Desk (Part 6)", () => {
  it("shows the table ranked for India with its five columns, the updated time, the held-back counter and the breaking strip", async () => {
    show();
    const t = await table();
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Time (IST)", "Story", "Outlets", "Driver", "Importance"]);
    const rows = within(t).getAllByRole("row").slice(1);
    expect(rows.map((r) => within(r).getByRole("button").textContent)).toEqual(["RBI keeps the repo rate at 6.5%", "Fed holds rates steady", "Boj review next week"]);
    expect(within(rows[0]).getByText("11:00 IST")).toBeTruthy();
    expect(within(rows[0]).getByText("Reserve Bank of India", { selector: ".wdk-ents li" })).toBeTruthy();
    expect(within(rows[0]).getByText("The Reserve Bank of India left its policy rate unchanged.")).toBeTruthy();
    expect(within(rows[0]).getByText("Official")).toBeTruthy();
    expect(within(rows[0]).getByText("RBI policy")).toBeTruthy();
    expect(within(rows[0]).getByLabelText("Importance high, 82 of 100")).toBeTruthy();
    expect(within(rows[2]).getByLabelText("No driver")).toBeTruthy();
    expect(screen.getByText("Updated 11:20 IST")).toBeTruthy();
    expect(screen.getByTitle("2 tip headlines held back in the last 24 hours").textContent).toBe("2 tip headlines held back in 24 hours");
    const brk = await screen.findByRole("region", { name: /Breaking/ });
    expect(within(brk).getByRole("link", { name: /SEC adopts a rule/ }).getAttribute("href")).toBe("https://sec.example/r");
    fireEvent.click(within(brk).getByRole("button", { name: "Monetary Policy Statement, 2031-32" }));
    expect(where()).toBe("/world?story=1");
    expect(screen.getByText(/It is not a recommendation\. Information only, not investment advice\./, { selector: ".wdk-foot p" })).toBeTruthy();
    expect(document.querySelector('script[type="application/ld+json"]')).toBeNull();
  });

  it("switches region tabs with their counts and keeps them in the address", async () => {
    show();
    await table();
    const tabs = await screen.findByRole("tablist", { name: "Region" });
    expect(within(tabs).getByRole("tab", { name: /World/ }).getAttribute("aria-selected")).toBe("true");
    fireEvent.click(within(tabs).getByRole("tab", { name: /US/ }));
    expect(where()).toBe("/world?tab=us");
    expect(await screen.findByText("1 story, most important for India first")).toBeTruthy();
    expect(data.calls.some((u) => u.startsWith("/api/world/stories?tab=us"))).toBe(true);
    expect(data.calls.some((u) => u.startsWith("/api/world/counts?tab=us"))).toBe(true);
  });

  it("opens the filters, keeps a chip in the address, lists it as in use and clears it", async () => {
    show();
    await table();
    const btn = screen.getByRole("button", { name: "Filters" });
    fireEvent.click(btn);
    expect(btn.getAttribute("aria-expanded")).toBe("true");
    const panel = screen.getByRole("region", { name: "Filters" });
    for (const g of ["Market", "Corporate activity", "Country", "Provider", "Driver", "Indian sector", "Importance", "Official only", "Language", "Watchlist", "Instrument"])
      expect(within(panel).getByRole("group", { name: g })).toBeTruthy();
    expect((within(panel).getByRole("button", { name: /Results/ }) as HTMLButtonElement).disabled).toBe(true);   // none in these stories
    fireEvent.click(within(panel).getByRole("button", { name: /Official releases only/ }));
    expect(where()).toBe("/world?official=1");
    expect(await screen.findByText("1 story, most important for India first")).toBeTruthy();
    fireEvent.click(within(within(panel).getByRole("group", { name: "Country" })).getByRole("button", { name: /Top 20 economies/ }));
    expect(where()).toBe("/world?official=1&country=TOP20");
    const used = screen.getByRole("list", { name: "Filters in use" });
    expect(within(used).getByRole("button", { name: "Remove the filter Top 20 economies" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Filters (2)" })).toBeTruthy();
    fireEvent.click(within(used).getByRole("button", { name: "Clear all" }));
    expect(where()).toBe("/world");
    fireEvent.click(within(screen.getByRole("tablist", { name: "Region" })).getByRole("tab", { name: /India/ }));
    fireEvent.click(within(screen.getByRole("group", { name: "Language" })).getByRole("button", { name: /Japanese/ }));
    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect(where()).toBe("/world?tab=india");                         // the region tab stays
  });

  it("asks a visitor to sign in for the watchlist chip; a member's watchlist and an instrument go to the route as symbols", async () => {
    show();
    await table();
    fireEvent.click(screen.getByRole("button", { name: "Filters" }));
    const wl = screen.getByRole("group", { name: "Watchlist" });
    expect(within(wl).getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/login?next=%2Fworld");
    const inst = screen.getByRole("group", { name: "Instrument" });
    fireEvent.change(within(inst).getByLabelText("Instrument"), { target: { value: "reliance" } });
    fireEvent.click(within(inst).getByRole("button", { name: "Show" }));
    expect(where()).toBe("/world?sym=RELIANCE");
    await screen.findByRole("button", { name: "Remove the filter RELIANCE" });
    expect(data.calls.some((u) => u.includes("symbols=RELIANCE"))).toBe(true);
    cleanup();
    data.user = { id: 7 };
    show();
    await table();
    fireEvent.click(screen.getByRole("button", { name: "Filters" }));
    expect(within(screen.getByRole("group", { name: "Watchlist" })).getByText(/Your watchlists are empty|My watchlists/)).toBeTruthy();
  });

  it("reads a story in the pane: summary first, the lead headline and Read at, names, the official release, coverage and the timeline", async () => {
    show("/world?story=1");
    const pane = await screen.findByRole("complementary", { name: "Reading pane" });
    const art = await within(pane).findByRole("article");
    const sum = within(art).getByText(/left its policy rate unchanged/, { selector: ".wdk-sum" });
    const h = within(art).getByRole("heading", { level: 2, name: "RBI keeps the repo rate at 6.5%" });
    expect(sum.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(sum).getByText("AI-assisted · Not reviewed")).toBeTruthy();
    expect(within(art).getByRole("link", { name: /Read at Reserve Bank of India/ }).getAttribute("href")).toBe("https://rbi.example/press/1");
    expect(within(art).getByRole("link", { name: "RBI policy" }).getAttribute("href")).toBe("/world/drivers/rbi-policy");
    expect(within(art).getByText("Financial Services")).toBeTruthy();
    expect(within(art).getByText("1 tip headline held back.")).toBeTruthy();
    const off = await within(art).findByRole("region", { name: "Official release" });
    expect(within(off).getByText("Agency: Reserve Bank of India")).toBeTruthy();
    expect(within(off).getByRole("link", { name: /Read the full release at Reserve Bank of India/ })).toBeTruthy();
    const reps = within(art).getByRole("list", { name: "Reports of this story" });
    expect(within(reps).getAllByRole("listitem")).toHaveLength(3);   // two reports, one detail line
    expect(within(reps).getByRole("link", { name: /RBI holds rates as expected/ }).getAttribute("href")).toBe("https://news.example/rbi");
    expect(within(art).getByRole("heading", { name: "Coverage · 2 reports" })).toBeTruthy();
    const tl = within(art).getByRole("region", { name: "Story timeline" });
    expect(within(tl).getByText("First reported by Reserve Bank of India (official release)")).toBeTruthy();
    expect(within(art).getByRole("link", { name: "Open the story page" }).getAttribute("href")).toBe("/world/story/1");
    expect(art.querySelector("img")).toBeNull();                       // never a publisher's picture
    expect(within(art).getByText(/FinLit's AI writing help/)).toBeTruthy();
    fireEvent.click(within(art).getByRole("button", { name: "Close the story (Esc)" }));
    expect(where()).toBe("/world");
  });

  it("works from the keys: j and k move, Enter opens, Esc closes, '/' searches, Alt+Shift+F shows the filters", async () => {
    show();
    const t = await table();
    const rows = () => within(t).getAllByRole("row").slice(1);
    expect(rows()[0].getAttribute("aria-selected")).toBe("true");
    key("j");
    expect(rows()[1].getAttribute("aria-selected")).toBe("true");
    key("j"); key("j");
    expect(rows()[2].getAttribute("aria-selected")).toBe("true");   // stops at the last row
    key("k"); key("k");
    key("Enter");
    expect(where()).toBe("/world?story=1");
    key("j");
    expect(where()).toBe("/world?story=2");                           // an open pane follows the cursor on a computer
    key("Escape");
    expect(where()).toBe("/world");
    key("F", { code: "KeyF", altKey: true, shiftKey: true });
    expect(screen.getByRole("button", { name: "Filters" }).getAttribute("aria-expanded")).toBe("true");
    key("Escape");
    expect(screen.getByRole("button", { name: "Filters" }).getAttribute("aria-expanded")).toBe("false");
    key("/");
    const box = screen.getByRole("searchbox", { name: "Search the stories" });
    expect(document.activeElement).toBe(box);
    expect(rows()[1].getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(box, { key: "j" });
    expect(rows()[1].getAttribute("aria-selected")).toBe("true");     // typing a j does not move
    expect(rows()[2].getAttribute("aria-selected")).toBe("false");
  });

  it("searches a moment after typing stops, and Clear all empties the box", async () => {
    show();
    await table();
    const box = screen.getByRole("searchbox", { name: "Search the stories" }) as HTMLInputElement;
    fireEvent.change(box, { target: { value: "repo rate" } });
    expect(await screen.findByRole("button", { name: 'Remove the filter "repo rate"' })).toBeTruthy();
    expect(where()).toBe("/world?q=repo+rate");
    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect(where()).toBe("/world");
    expect(box.value).toBe("");
  });

  it("moves the cursor to a story opened from the address", async () => {
    show("/world?story=2");
    const t = await table();
    const rows = within(t).getAllByRole("row").slice(1);
    expect(rows[1].getAttribute("aria-selected")).toBe("true");
    expect(rows[0].getAttribute("aria-selected")).toBe("false");
  });

  it("opens the pane as a full-screen sheet on a phone", async () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("max-width: 899px"), addEventListener: () => {}, removeEventListener: () => {} }));
    show("/world?story=1");
    const sheet = await screen.findByRole("dialog", { name: "RBI keeps the repo rate at 6.5%" });
    expect(sheet.getAttribute("aria-modal")).toBe("true");
    expect(screen.queryByRole("complementary", { name: "Reading pane" })).toBeNull();
    fireEvent.click(within(sheet).getByRole("button", { name: "Close the story (Esc)" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows a member the 'not open yet' card while the switch is off, and administrators a banner", async () => {
    data.closed = true;
    show();
    expect(await screen.findByRole("heading", { name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    expect(data.calls).toEqual(["/api/world/status"]);                // no story is asked for
    cleanup();
    data.closed = false; data.adminOnly = true;
    show();
    await table();
    expect(screen.getByRole("note").textContent).toMatch(/^Administrators only/);
  });
});

describe("the story page (Part 6)", () => {
  it("shows the story with a level-one heading, no story-page link, no NewsArticle markup and Part 10's card between the release and the coverage", async () => {
    show("/world/story/1");
    const h = await screen.findByRole("heading", { level: 1, name: "RBI keeps the repo rate at 6.5%" });
    const art = h.closest("article")!;
    expect(within(art).getByText(/left its policy rate unchanged/)).toBeTruthy();
    expect(within(art).queryByRole("link", { name: "Open the story page" })).toBeNull();
    expect(within(art).queryByRole("button", { name: /Close/ })).toBeNull();
    expect(screen.getByRole("link", { name: "← Back to the Global Desk" }).getAttribute("href")).toBe("/world");
    expect(await within(art).findByRole("region", { name: "Official release" })).toBeTruthy();
    const off = art.querySelector(".wdk-off")!, cov = art.querySelector(".wdk-cov")!;
    const card = await within(art).findByRole("region", { name: "How this reaches India" });   // Part 10's card fills the slot between them
    expect(off.nextElementSibling).toBe(card);
    const ask = art.querySelector(".wak")!;                                                       // Part 20: "Ask FinLit AI about this story" follows the card
    expect(card.nextElementSibling).toBe(ask);
    expect(ask.nextElementSibling).toBe(cov);
    expect(within(ask as HTMLElement).getByRole("heading", { level: 3, name: "Ask FinLit AI about this story" })).toBeTruthy();
    expect(within(card).getByRole("heading", { level: 3, name: "How this reaches India" })).toBeTruthy();
    expect(card.textContent).toMatch(/No India link found\. None of the driver rules matched/);
    expect(data.calls).toContain("/api/world/stories/1/impact");
    expect(document.querySelector('script[type="application/ld+json"]')).toBeNull();
    expect(document.body.innerHTML).not.toMatch(/NewsArticle/);
  });

  it("says when a story is gone, and shows a member the 'not open yet' card", async () => {
    show("/world/story/99");
    expect(await screen.findByRole("heading", { level: 1, name: "No such story" })).toBeTruthy();
    cleanup();
    show("/world/story/abc");
    expect(await screen.findByRole("heading", { level: 1, name: "No such story" })).toBeTruthy();
    cleanup();
    data.closed = true;
    show("/world/story/1");
    expect(await screen.findByRole("heading", { level: 1, name: "The Global Desk is not open yet" })).toBeTruthy();
  });

  it("never links an unsafe address", async () => {
    show("/world");
    const t = await table();
    fireEvent.click(within(t).getByRole("button", { name: "Boj review next week" }));
    const pane = await screen.findByRole("complementary", { name: "Reading pane" });
    expect(within(pane).queryByRole("link", { name: /Read at/ })).toBeNull();
    expect(within(pane).getByText("BoJ review next week", { selector: ".wdk-mt" })).toBeTruthy();
  });
});
