// @vitest-environment jsdom
// Global Desk Part 0 (docs/WORLD.md): the public Sources page. Every source with what it is used for, how often it is read, its limits and the
// credit line shown with its data; filter chips by use and a search; the "How FinLit uses AI" and "Report a problem" notes; plain-word states.
// The two sources here are made up for the test (example.com).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldSourcesPage } from "./WorldSources";
import { filterSources, healthText, useCounts, type WorldSource } from "../lib/world";

const S = (o: Partial<WorldSource>): WorldSource => ({ id: "a", name: "Central bank press releases", kind: "official", uses: ["Official announcements"], region: "US",
  homepage: "https://example.com/", method: "RSS feed", refresh: "Every 5 minutes", delay: "On release", limits: "Posts a few items a week.",
  attribution: "Source: Example Central Bank.", note: "Rate decisions and statements for the breaking strip.", part: 3, status: "planned", health: "waiting",
  lastSuccess: null, newestItem: null, ...o });
const ROWS = [S({}), S({ id: "b", name: "World crude prices", uses: ["World markets", "Economy"], region: "GLOBAL", method: "Data file (CSV)", refresh: "Once a day",
  delay: "Daily", attribution: "Source: Example Statistics Office (CC BY 4.0).", note: "Brent and gold for the world markets tiles.", status: "active", health: "ok", inUse: true, shown: "On FinLit's public pages" })];
const AI = "Rules and FinLit's own data come first.";
const DISC = "Information only, not investment advice.";
const data = vi.hoisted(() => ({ fail: false }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async () => {
    if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
    return { sources: ROWS, count: 2, active: 1, aiNote: AI, disclaimer: DISC, asOf: "2026-12-06T12:00:00Z" };
  } };
});
afterEach(() => { cleanup(); data.fail = false; });

const show = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/world/sources"]}><Routes><Route path="/world/sources" element={<WorldSourcesPage />} /></Routes></MemoryRouter>
  </QueryClientProvider>);

describe("Global Desk sources page (Part 0)", () => {
  it("lists every source with its use, region, method, refresh, limits and credit line", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Global Desk sources" })).toBeTruthy();
    const row = (await screen.findByRole("link", { name: "Central bank press releases" })).closest("li")!;
    expect(row.getAttribute("class")).toBe("wd-src");
    const r = within(row);
    expect(r.getByText("Official announcements")).toBeTruthy();
    expect(r.getByText("United States")).toBeTruthy();
    expect(r.getByText("RSS feed")).toBeTruthy();
    expect(r.getByText("Every 5 minutes · On release")).toBeTruthy();
    expect(r.getByText(/Posts a few items a week\./)).toBeTruthy();
    expect(r.getByText(/Source: Example Central Bank\./)).toBeTruthy();
    expect(r.getByText("Arrives with the Global Desk")).toBeTruthy();
    expect(r.queryByText("In use now")).toBeNull();
    const used = within((await screen.findByRole("link", { name: "World crude prices" })).closest("li")!);
    expect(used.getByText("In use now").getAttribute("class")).toBe("wd-inuse");     // Part 22: the source serving its group now
    expect(within(screen.getByRole("link", { name: "World crude prices" }).closest("li")!).getByText("Working")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Central bank press releases" }).getAttribute("target")).toBe("_blank");
    expect(screen.getByText(/sources ·/).textContent).toMatch(/2 sources · 1 in use on FinLit today/);
  });

  it("filters by use and by a search word, and says when nothing matches", async () => {
    show();
    await screen.findByRole("link", { name: "World crude prices" });
    fireEvent.click(screen.getByRole("button", { name: /^Economy/ }));
    expect(screen.queryByRole("link", { name: "Central bank press releases" })).toBeNull();
    expect(screen.getByRole("link", { name: "World crude prices" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^All/ }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzz" } });
    expect(screen.getByText(/No source matches “zzz”/)).toBeTruthy();
  });

  it("shows the AI note, the Report a problem address and the disclaimer", async () => {
    show();
    expect(await screen.findByText(AI)).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Report a problem" })).toBeTruthy();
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

describe("lib/world helpers", () => {
  it("names each state in plain words", () => {
    expect(healthText({ health: "ok", status: "active" }).label).toBe("Working");
    expect(healthText({ health: "stale", status: "active" }).label).toBe("Behind schedule");
    expect(healthText({ health: "failing", status: "active" }).label).toBe("Not answering");
    expect(healthText({ health: "off", status: "active" }).label).toBe("Paused");
    expect(healthText({ health: "waiting", status: "active" }).label).toBe("In use");
    expect(healthText({ health: "waiting", status: "planned" }).label).toBe("Arrives with the Global Desk");
  });
  it("counts uses most first and filters", () => {
    expect(useCounts(ROWS)).toEqual([["Economy", 1], ["Official announcements", 1], ["World markets", 1]]);
    expect(filterSources(ROWS, "", "india").length).toBe(0);
    expect(filterSources(ROWS, "", "crude").map((x) => x.id)).toEqual(["b"]);
  });
  it("the page is routed and its styles stay scoped (wd-)", () => {
    const app = readFileSync(join(__dirname, "../App.tsx"), "utf8");
    expect(app).toMatch(/<Route path="world\/sources" element=\{<WorldSourcesPage \/>\} \/>/);
    const css = readFileSync(join(__dirname, "../styles/world.css"), "utf8");
    for (const sel of css.match(/^\.[a-z][\w-]*/gm) || []) expect(sel.startsWith(".wd")).toBe(true);
  });
  it("task #576 (Part 1): a source says where its figures are shown, when the register says so", async () => {
    show();
    const b = (await screen.findByRole("heading", { name: "World crude prices" })).closest("li")!;
    expect(within(b).getByText("Shown").nextElementSibling!.textContent).toBe("On FinLit's public pages");
    const a = screen.getAllByRole("listitem").find((li) => li !== b && li.classList.contains("wd-src"))!;
    expect(within(a).queryByText("Shown")).toBeNull();
  });
});
