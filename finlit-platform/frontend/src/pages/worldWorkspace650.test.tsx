// @vitest-environment jsdom
// Global Desk Part 21 (docs/WORLD.md D125-D132, task #650): the terminal layout of /world, Hindi and the phone hub. The workspace's toolbar (density
// kept in this browser, the language, the keys list), the resizable panels (sizes kept, storage that throws does not break the page), the keys
// (o opens, "?" lists them, "g" then m/c/d/b jumps to a panel, nothing while typing, "/" stays the desk's), the rail's panels loaded only when on
// screen and each behind its own route's gate, Hindi for FinLit's own words only (headlines and numbers as published), and the phone's World hub
// with its five bottom tabs. The stories here are made up.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { WorldDeskPage } from "./WorldDesk";
import { EN } from "../lib/worldI18n";
import { goPanel, GO_MS } from "../lib/worldDesk";
import { LAYOUT_KEY, DENSITY_KEY, parseSizes, SIZES } from "../components/world/Workspace";

const imp = { score: 80, level: "high", label: "High", parts: { official: 25, coverage: 20, india: 15, recency: 20 } };
const story = (id: number, title: string, driver: { code: string; name: string } | null) => ({
  id, title, lead: { url: `https://news.example/${id}`, outlet: "Example Wire", kind: "media", kindLabel: "Report", credit: "Example Wire", publishedAt: "2032-03-10T05:30:00Z",
    language: "en", translation: null }, summary: null, facts: "Reported by 3 outlets.", outlets: 3, items: 3, outletsText: "3 outlets", firstSeen: "2032-03-10T05:00:00Z",
  lastSeen: "2032-03-10T05:30:00Z", firstSeenText: "10:30 IST", official: false, officialSource: null, hiddenTips: 0, hiddenText: null, languages: ["en"], region: "world",
  status: "open", version: 1, entities: [], importance: imp, driver, drivers: driver ? [driver] : [], sectors: [], countries: [], tabs: ["world"], markets: [], corporate: [],
  outletNames: ["Example Wire"], lastSeenText: "11:00 IST", lastSeenFull: "11:00 IST, 10 Mar 2032" });
const STORIES = [story(1, "Brent rises 3% after OPEC+ meeting", { code: "crude-oil", name: "Crude oil" }), story(2, "Rupee ends at 84.20 a dollar", { code: "rupee", name: "Rupee move" })];
const TOTALS = { open: 2, mediaItems24h: 4, outlets24h: 2, heldBack24h: 0, heldBackText: "", updated: "2032-03-10T05:50:00Z", updatedText: "Updated 11:20 IST" };
const COUNTS = { total: 2, tabs: [{ id: "world", label: "World", n: 2 }], markets: [], corporate: [], countries: [], top20: 0, outlets: [], drivers: [], sectors: [], importance: [],
  official: 0, languages: [], top20Codes: [], totals: TOTALS, asOf: "" };
const MARKETS = { tabs: [{ id: "global", label: "Global", line: "" }], tiles: [
  { key: "brent", label: "Brent crude", tab: "global", group: "", unit: "US$/bbl", class: "commodity", india: "", driver: null, driverUrl: null, value: 84.5, d1: 1.25,
    state: "open", source: "Example Feed", sourceId: "x", delay: "15 min", asOf: "2032-03-10", asOfKind: "day", why: null }],
  gift: {}, adrs: { rows: [] }, gauges: [], gaugesPlanned: [], em: { rows: [] }, summary: {}, credits: [], disclaimer: "", ran: null, builtAt: "", asOfIst: "As of 11:20 IST" };
const HI_LABELS: Record<string, string> = { "feed.time": "समय (IST)", "feed.story": "कहानी", "feed.outlets": "आउटलेट", "feed.driver": "ड्राइवर", "feed.importance": "महत्व",
  "driver.crude-oil.name": "कच्चा तेल", "panel.markets": "बाज़ार", "desk.langNote": "हिन्दी में FinLit के अपने शब्द दिखते हैं।" };
const I18N = { lang: "hi", name: "हिन्दी", labels: { ...EN, ...HI_LABELS, "driver.rupee.name": "Rupee move" }, english: { ...EN, "driver.crude-oil.name": "Crude oil", "driver.rupee.name": "Rupee move" },
  fallback: ["driver.rupee.name"], counts: { keys: 3, translated: 2 }, note: "" };

const data = vi.hoisted(() => ({ calls: [] as string[], heat: "plan" as "plan" | "ok" }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => null }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.calls.push(url);
    if (url === "/api/world/status") return { desk: true, adminOnly: false };
    if (url.startsWith("/api/world/wire")) return { items: [], count: 0, filters: {}, sources: {}, note: "", asOf: "" };
    if (url.startsWith("/api/world/counts")) return COUNTS;
    if (url.startsWith("/api/world/stories?")) return { stories: STORIES, count: 2, total: 2, offset: 0, totals: TOTALS, note: "", asOf: "" };
    if (url === "/api/world/markets") return MARKETS;
    if (url === "/api/world/i18n?lang=hi") return I18N;
    if (url.startsWith("/api/world/sector-heat")) throw new real.ApiError(403, { status: "plan_required", detail: "Gold" });
    if (url.startsWith("/api/world/brief")) throw new real.ApiError(401, { status: "signin" });
    throw new real.ApiError(404, { status: "not_found" } as never);
  } };
});

let seen = true;      // what the stubbed IntersectionObserver reports
beforeEach(() => {
  try { localStorage.clear(); } catch { /* none */ }
  seen = true;
  vi.stubGlobal("IntersectionObserver", class {
    cb: (e: { isIntersecting: boolean }[]) => void;
    constructor(cb: (e: { isIntersecting: boolean }[]) => void) { this.cb = cb; }
    observe() { if (seen) this.cb([{ isIntersecting: true }]); }
    disconnect() {}
  });
});
afterEach(() => { cleanup(); data.calls.length = 0; vi.unstubAllGlobals(); vi.restoreAllMocks(); });

function Where() { const l = useLocation(); return <i data-testid="where">{l.pathname + l.search}</i>; }
const show = (path = "/world") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Where /><Routes><Route path="/world" element={<WorldDeskPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent;
const key = (k: string, o: Partial<KeyboardEventInit> = {}) => fireEvent.keyDown(window, { key: k, ...o });
const phone = () => vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("max-width: 899px") || q.includes("max-width: 768px"), addEventListener: () => {}, removeEventListener: () => {} }));

describe("the workspace on a computer (Part 21)", () => {
  it("lays out the markets strip, the feed, the pane and the rail's four panels, each panel asking its own route", async () => {
    show();
    await screen.findByRole("table");
    expect(await screen.findByText("Brent crude")).toBeTruthy();
    expect(screen.getByText("As of 11:20 IST", { exact: false })).toBeTruthy();
    for (const h of ["Calendar", "Sector heat", "Coverage and tone", "Brief"]) expect(screen.getByRole("heading", { name: h })).toBeTruthy();
    // sector heat keeps its Gold tier and the brief its sign-in: the panels say so, nothing is widened
    expect(await screen.findByText(/Part of the Gold and Platinum plans/)).toBeTruthy();
    expect(await screen.findByText(/Sign in to see this panel/)).toBeTruthy();
    expect(data.calls).toContain("/api/world/sector-heat?window=24h");
    expect(screen.getAllByRole("separator")).toHaveLength(2);
  });

  it("loads a rail panel only when it comes into view", async () => {
    seen = false;
    show();
    await screen.findByRole("table");
    await screen.findByText("Brent crude");
    expect(data.calls.some((u) => u.startsWith("/api/world/calendar") || u.startsWith("/api/world/sector-heat") || u.startsWith("/api/world/brief"))).toBe(false);
  });

  it("keeps the density in this browser and tightens the rows", async () => {
    show();
    await screen.findByRole("table");
    const bar = screen.getByRole("toolbar", { name: "Workspace settings" });
    fireEvent.click(within(bar).getByRole("button", { name: "Compact" }));
    expect(document.querySelector(".wsx-compact")).toBeTruthy();
    expect(localStorage.getItem(DENSITY_KEY)).toBe("compact");
    cleanup();
    show();
    await screen.findByRole("table");
    expect(document.querySelector(".wsx-compact")).toBeTruthy();
  });

  it("resizes the feed and the rail from the keys, keeps the sizes, resets them, and survives storage that throws", async () => {
    show();
    await screen.findByRole("table");
    const [feed, rail] = screen.getAllByRole("separator");
    expect(feed.getAttribute("aria-valuenow")).toBe(String(SIZES.feed));
    fireEvent.keyDown(feed, { key: "ArrowRight" });
    fireEvent.keyDown(rail, { key: "ArrowLeft", shiftKey: true });       // the rail sits after its bar: left widens it
    expect(feed.getAttribute("aria-valuenow")).toBe(String(SIZES.feed + 16));
    expect(rail.getAttribute("aria-valuenow")).toBe(String(SIZES.rail + 64));
    expect(JSON.parse(localStorage.getItem(LAYOUT_KEY)!)).toEqual({ feed: SIZES.feed + 16, rail: SIZES.rail + 64 });
    fireEvent.click(screen.getByRole("button", { name: "Reset the panel sizes" }));
    expect(feed.getAttribute("aria-valuenow")).toBe(String(SIZES.feed));
    expect(localStorage.getItem(LAYOUT_KEY)).toBeNull();
    expect(parseSizes('{"feed": 99999, "rail": 1}')).toEqual({ feed: 900, rail: 240 });
    expect(parseSizes("not json")).toBeNull();
    cleanup();
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    show();
    await screen.findByRole("table");
    fireEvent.keyDown(screen.getAllByRole("separator")[0], { key: "ArrowRight" });
    expect(screen.getAllByRole("separator")[0].getAttribute("aria-valuenow")).toBe(String(SIZES.feed + 16));
  });
});

describe("the keys (Part 21)", () => {
  it("'?' lists every key and Esc closes the list; 'o' opens the story under the cursor", async () => {
    show();
    await screen.findByRole("table");
    key("?");
    const dlg = screen.getByRole("dialog", { name: "Keyboard shortcuts" });
    for (const w of ["Next and previous story", "Open the story", "Search the stories", "Go to the markets", "Go to the calendar", "Go to the stories", "Go to the brief",
      "Show this list"]) expect(within(dlg).getByText(w)).toBeTruthy();
    expect(within(dlg).getByText(/do nothing while the cursor is in a search or form box/)).toBeTruthy();
    key("Escape");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(where()).toBe("/world");
    key("j");
    key("o");
    expect(where()).toBe("/world?story=2");
  });

  it("'g' then m, c, d or b goes to that panel; nothing happens while typing", async () => {
    show();
    await screen.findByRole("table");
    key("g"); key("m");
    expect(document.activeElement?.id).toBe("wsx-p-markets");
    key("g"); key("c");
    expect(document.activeElement?.id).toBe("wsx-p-calendar");
    key("g"); key("b");
    expect(document.activeElement?.id).toBe("wsx-p-brief");
    key("g"); key("d");
    expect(document.getElementById("wdk-feed")!.contains(document.activeElement)).toBe(true);   // the story under the cursor
    expect(document.activeElement?.textContent).toBe("Brent rises 3% after OPEC+ meeting");
    const box = screen.getByRole("searchbox");
    box.focus();
    fireEvent.keyDown(box, { key: "?" });
    fireEvent.keyDown(box, { key: "g" }); fireEvent.keyDown(box, { key: "m" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(box);
    expect(goPanel(1000, 1000 + GO_MS + 1, "m")).toBeNull();
    expect(goPanel(1000, 1200, "x")).toBeNull();
    expect(goPanel(null, 1200, "m")).toBeNull();
  });

  it("'/' goes to the desk's search and does not also open the site's search", async () => {
    const site = vi.fn();
    const k = (e: KeyboardEvent) => { if (e.key === "/") site(); };
    addEventListener("keydown", k);      // the site's own key (Layout.tsx) listens on the window like this
    try {
      show();
      await screen.findByRole("table");
      key("/");
      expect(document.activeElement).toBe(screen.getByRole("searchbox"));
      expect(site).not.toHaveBeenCalled();
    } finally { removeEventListener("keydown", k); }
  });
});

describe("Hindi (Part 21)", () => {
  it("shows FinLit's own words in Hindi from the route, with English where a line is missing; headlines and numbers stay", async () => {
    show();
    const t = await screen.findByRole("table");
    expect(data.calls).not.toContain("/api/world/i18n?lang=hi");      // nothing asked until Hindi is chosen
    fireEvent.click(screen.getByRole("button", { name: "हिन्दी" }));
    await waitFor(() => expect(within(t).getAllByRole("columnheader")[0].textContent).toBe("समय (IST)"));
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["समय (IST)", "कहानी", "आउटलेट", "ड्राइवर", "महत्व"]);
    expect(within(t).getByText("कच्चा तेल")).toBeTruthy();
    expect(within(t).getByText("Rupee move")).toBeTruthy();                        // no Hindi line: English
    expect(within(t).getByText("Brent rises 3% after OPEC+ meeting")).toBeTruthy();  // a headline as published
    expect(within(t).getByText("Rupee ends at 84.20 a dollar")).toBeTruthy();
    expect(screen.getAllByText("Example Wire").length).toBeGreaterThan(0);          // source names as published
    expect(localStorage.getItem("finlit-world-lang")).toBe("hi");
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    await waitFor(() => expect(within(t).getAllByRole("columnheader")[0].textContent).toBe("Time (IST)"));
  });
});

describe("the World hub on a phone (Part 21)", () => {
  it("shows five bottom tabs; Desk is the table, Markets the strip as a list, kept in the address", async () => {
    phone();
    show();
    await screen.findByRole("table");
    const tabs = within(screen.getByRole("tablist", { name: "World hub sections" })).getAllByRole("tab");
    expect(tabs.map((x) => x.textContent)).toEqual(["Desk", "Markets", "Calendar", "Drivers", "Brief"]);
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    expect(screen.queryAllByRole("separator")).toHaveLength(0);                    // no resizing and no rail on a phone
    fireEvent.click(tabs[1]);
    expect(where()).toBe("/world?panel=markets");
    expect(await screen.findByText("Brent crude")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    expect(document.querySelector(".wsx-mk-stack")).toBeTruthy();
    fireEvent.click(within(screen.getByRole("tablist", { name: "World hub sections" })).getByRole("tab", { name: "Brief" }));
    expect(await screen.findByText(/Sign in to see this panel/)).toBeTruthy();
  });
});

describe("the styles (Part 21)", () => {
  const css = readFileSync(join(__dirname, "../styles/world-workspace.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("draws no two-column grid on a phone and keeps the tabs above the site's bottom bar", () => {
    const phoneCss = css.split("@media (max-width: 768px)")[1].split("@media (max-width: 760px)")[0];
    for (const m of phoneCss.matchAll(/grid-template-columns:\s*([^;]+);/g)) {
      expect(m[1].trim() === "minmax(0, 1fr)" || m[1].trim() === "repeat(5, minmax(0, 1fr))" || m[1].includes("auto"), m[1]).toBe(true);
    }
    expect(phoneCss).toMatch(/\.wsx-tabs \{ position: sticky; bottom: calc\(var\(--ui-bar-h\) \+ 1px/);
    expect(phoneCss).toMatch(/html:has\(\.wsx-tabs\) \.ma-fab \{ bottom: calc\(var\(--ui-bar-h\) \+ var\(--wsx-tabs-h, 56px\)/);
    expect(css).not.toMatch(/rgba?\(|#[0-9a-f]{3,6}\b/i);
  });
});
