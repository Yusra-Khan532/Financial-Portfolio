// @vitest-environment jsdom
// Task #616, pack 12 (Your screens and baskets): the followed ready-made lists ("+0 joined · 1 left since 4 Dec", the history route's own figures, served
// by GET /api/screener/presets/followed) and the saved baskets (their change chip), each row opening its Changes view; sample baskets, marked, until a
// basket exists; off by default except for "Researches stocks". Sideways scroll, clipping and console errors at 1440 / 1280 / 1024 / 390 px are checked
// in a real browser (screenshots in the pull request).
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { FollowedList, ScreenBasket } from "../../../lib/fdScreens";

let flags: Record<string, boolean> = {};
vi.mock("../../../lib/features", () => ({ useFeature: (n: string) => flags[n] === true }));
let lists: FollowedList[] | "fail" = [];
let baskets: ScreenBasket[] | "fail" = [];
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => {
    if (url === "/api/screener/presets/followed") { if (lists === "fail") throw new Error("down"); return { lists, max: 12 }; }
    if (url === "/api/screener/baskets") { if (baskets === "fail") throw new Error("down"); return { baskets, max: 100, plan: "gold" }; }
    if (url.includes("/changes")) return { runs: [], changes: [], more: false, next: null, savedOn: "2026-12-01T06:30:00+00:00", start: null, keepMonths: 12 };
    throw new Error("unexpected " + url);
  } }));
const { ScreensBody, ScreensTools, SCREENS_NOTE } = await import("./Screens");
const { basketHref, basketPill, closeChip, listHref, listPill, useScreens } = await import("../../../lib/fdScreens");
const { BasketLog } = await import("../../../p1/baskets/BasketLog");
const { FD_OWN, FD_PEOPLE, fdPreset } = await import("../../../lib/fdLayout");

const TOP: FollowedList = { id: "highest-rated-large", name: "Highest-rated large caps", group: "Top rated", chips: [], options: [], locked: false,
  date: "2026-12-05", count: 32, joined: 0, left: 1, prev: "2026-12-04" };
const GROW: FollowedList = { id: "fast-growers", name: "Fast growers", group: "Growth", chips: ["trend", "large"], options: ["Large caps"], locked: false,
  date: "2026-12-04", count: 12, joined: 2, left: 0, prev: "2026-12-03" };
const base = { query: "P/E < 15", note: null, columns: [], sort: null, recent: false, createdAt: "2026-12-01T06:30:00+00:00", updatedAt: "2026-12-01T06:30:00+00:00",
  countedAt: null, status: "ok" as const, stale: false };
const VALUE: ScreenBasket = { ...base, id: "b-value", name: "Low P/E, high ROCE", count: 31, unseen_changes: 3, unseen_joined: 1, unseen_left: 2,
  lastRun: { d: "2026-12-05", kind: "run", count: 31, joined: 1, left: 2, chip: "+1 joined · 2 left after the 5 Dec close" } };
const QUIET: ScreenBasket = { ...base, id: "b-quiet", name: "Debt-free mid caps", count: 18, unseen_changes: 0, unseen_joined: 0, unseen_left: 0,
  lastRun: { d: "2026-12-05", kind: "run", count: 18, joined: 0, left: 0, chip: "No change after the 5 Dec close" } };

function Section({ gold = true }: { gold?: boolean }) {
  const d = useScreens(true);
  return <section id="fd-screens"><p className="note">{SCREENS_NOTE}</p><ScreensTools d={d} menu={<a href="/query-builder">Open</a>} /><ScreensBody d={d} gold={gold} /></section>;
}
const show = (gold = true) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Section gold={gold} /></MemoryRouter></QueryClientProvider>);
const rows = () => [...document.querySelectorAll(".fd-sb-r")].map((a) => [a.querySelector("b")!.textContent, a.querySelector("small")!.textContent, a.querySelector("em")!.textContent, a.getAttribute("href")]);

beforeEach(() => { flags = { p1_track: true, p1_baskets_log: true }; lists = [TOP, GROW]; baskets = [VALUE, QUIET]; });
afterEach(cleanup);

describe("task #616 pack 12 · the helpers", () => {
  it("a followed list: the pack's chip from the latest saved list and the one before it; a first list, none yet, and a locked one", () => {
    expect(listPill(TOP)).toBe("+0 joined · 1 left since 4 Dec");
    expect(listPill({ ...TOP, joined: null, left: null, prev: null })).toBe("First saved list on 5 Dec");
    expect(listPill({ ...TOP, date: null })).toBe("No saved list yet");
    expect(listPill({ ...TOP, locked: true })).toBe("Gold plan");
  });
  it("a followed list opens the screen as it was followed, on Changes while that view is switched on", () => {
    expect(listHref(TOP, true)).toBe("/advanced-score-screener?preset=highest-rated-large&chip=none&view=changes");
    expect(listHref(GROW, true)).toBe("/advanced-score-screener?preset=fast-growers&chip=trend&chip=large&view=changes");
    expect(listHref(GROW, false)).toBe("/advanced-score-screener?preset=fast-growers&chip=trend&chip=large");
  });
  it("a basket: the changes since the member last looked, else its newest run; its Changes tab while the change log is switched on", () => {
    expect(basketPill(VALUE)).toBe("1 joined · 2 left since you last looked");
    expect(basketPill({ ...VALUE, unseen_joined: 1, unseen_left: 0 })).toBe("1 joined since you last looked");
    expect(basketPill(QUIET)).toBe("No change after the 5 Dec close");
    expect(basketPill({ ...QUIET, lastRun: { d: "2026-12-02", kind: "start", count: 18, joined: 0, left: 0, chip: null } })).toBe("Change log started after the 2 Dec close");
    expect(basketPill({ ...QUIET, lastRun: null })).toBe("No change log yet");
    expect(basketHref(VALUE, true)).toBe("/query-builder?view=baskets&changes=b-value");
    expect(basketHref(VALUE, false)).toBe("/query-builder?view=baskets");
  });
  it("the header chip is the latest close any row's figures are from", () => {
    expect(closeChip({ lists: [TOP, GROW], baskets: [], listsState: "ok", basketsState: "ok" })).toBe("After the 5 Dec close");
    expect(closeChip({ lists: [{ ...TOP, locked: true }], baskets: [], listsState: "ok", basketsState: "ok" })).toBeNull();
  });
});

describe("task #616 pack 12 · the section", () => {
  it("one row per followed list, then per basket: name, what it is, the change chip, and a link to its Changes", async () => {
    show();
    await waitFor(() => expect(rows()).toHaveLength(4));
    expect(rows()).toEqual([
      ["Highest-rated large caps", "Ready-made list · Top rated · 32 companies", "+0 joined · 1 left since 4 Dec", "/advanced-score-screener?preset=highest-rated-large&chip=none&view=changes"],
      ["Fast growers", "Ready-made list · Growth · Large caps · 12 companies", "+2 joined · 0 left since 3 Dec", "/advanced-score-screener?preset=fast-growers&chip=trend&chip=large&view=changes"],
      ["Low P/E, high ROCE", "Your basket · 31 companies", "1 joined · 2 left since you last looked", "/query-builder?view=baskets&changes=b-value"],
      ["Debt-free mid caps", "Your basket · 18 companies", "No change after the 5 Dec close", "/query-builder?view=baskets&changes=b-quiet"],
    ]);
    expect([...document.querySelectorAll(".fd-sb-p.fd-hot")].map((e) => e.textContent)).toEqual(["+0 joined · 1 left since 4 Dec", "+2 joined · 0 left since 3 Dec", "1 joined · 2 left since you last looked"]);
    expect(screen.getByText("After the 5 Dec close")).toBeTruthy();
    expect(screen.queryByText(/sample basket/i)).toBeNull();
    expect([...document.querySelectorAll(".fd-ft a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Ready-made screens →", "/advanced-score-screener"], ["Your baskets →", "/query-builder?view=baskets"]]);
  });
  it("with the change log switched off, a basket opens on the list of saved baskets instead", async () => {
    flags = { p1_track: true, p1_baskets_log: false };
    show();
    await waitFor(() => expect(rows()).toHaveLength(4));
    expect(rows()[2][3]).toBe("/query-builder?view=baskets");
  });
  it("no basket yet: the pack's sample baskets, marked as samples, with the way to make one", async () => {
    baskets = [];
    show();
    await waitFor(() => expect(rows()).toHaveLength(4));
    expect(rows().slice(2)).toEqual([
      ["Low P/E, low debt", "Your basket · 31 companies · sample basket", "1 joined · 2 left since you last looked", "/query-builder"],
      ["Steady dividend payers", "Your basket · 18 companies · sample basket", "1 joined since you last looked", "/query-builder"],
    ]);
    expect(screen.getByText(/^Sample baskets: save a basket/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Make a basket →" }).getAttribute("href")).toBe("/query-builder");
  });
  it("no followed list: says how to follow one (Gold), or that ready-made screens are on Gold (Silver)", async () => {
    lists = [];
    show();
    expect(await screen.findByText(/You follow no ready-made list yet/)).toBeTruthy();
    cleanup();
    show(false);
    expect(await screen.findByText(/Ready-made screens, and following their changes, are part of the Gold plan/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See plans →" }).getAttribute("href")).toBe("/plans");
  });
  it("only samples: the header chip says Sample baskets", async () => {
    lists = [];
    baskets = [];
    show();
    expect(await screen.findByText("Sample baskets")).toBeTruthy();
  });
  it("a failed load says which part could not be loaded", { timeout: 10000 }, async () => {
    lists = "fail";
    baskets = "fail";
    show();
    expect(await screen.findByText("The ready-made lists you follow could not be loaded. Try again in a moment.", undefined, { timeout: 5000 })).toBeTruthy();   // after its one retry
    expect(screen.getByText("Your baskets could not be loaded. Try again in a moment.")).toBeTruthy();
    expect(screen.queryByText(/sample basket/i)).toBeNull();
  });
});

describe("task #616 pack 12 · the Changes links land on Changes", () => {
  it("?changes=<basket id> opens that basket's row on its Changes tab; another basket stays folded", async () => {
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/query-builder?changes=b-value"]}><ul>
      <li data-b="value"><BasketLog b={VALUE} onRun={() => {}} /></li><li data-b="quiet"><BasketLog b={QUIET} onRun={() => {}} /></li></ul></MemoryRouter></QueryClientProvider>);
    const v = document.querySelector<HTMLElement>('[data-b="value"]')!, q = document.querySelector<HTMLElement>('[data-b="quiet"]')!;
    expect(within(v).getByRole("tab", { name: /Changes/ }).getAttribute("aria-selected")).toBe("true");
    expect(within(q).queryByRole("tab")).toBeNull();
  });
});

describe("task #616 pack 12 · wiring and styles", () => {
  it("off by default except for Researches stocks; a card of its own", () => {
    expect(fdPreset("research").hidden).not.toContain("screens");
    expect(fdPreset("research").order[0]).toBe("screens");
    for (const k of ["start", "long", "daily", "funds", "income"] as const) expect(FD_PEOPLE[k].hide).toContain("screens");
    expect(FD_OWN.screens).toBeDefined();
    const dash = readFileSync(resolve(__dirname, "../../../pages/Dashboard.tsx"), "utf8");
    expect(dash).toContain('const screens = useScreens(!!user && (!L.hidden.includes("screens") || forced === "screens"));');
    expect(dash).toContain('{r.id === "screens" && <ScreensBody d={screens} gold={has(PLAN_FOR_PRISM)} />}');
  });
  it("its rules sit under .fd and its classes are fd-sb- prefixed, with no raw colours", () => {
    const css = readFileSync(resolve(__dirname, "fd.css"), "utf8");
    const from = css.indexOf("/* ---------- Task #616 (pack 12)"), to = css.indexOf("/* ---------- Task #616 (pack", from + 10);
    const block = css.slice(from, to < 0 ? undefined : to);      // pack 12's own block, up to the next pack's
    const sels = block.replace(/\/\*[\s\S]*?\*\//g, "").match(/[^{}]+(?=\{)/g)!.map((s) => s.trim()).filter((s) => !s.startsWith("@"));
    for (const s of sels.flatMap((x) => x.split(/,(?![^(]*\))/)).map((x) => x.trim())) expect(s).toMatch(/^\.fd \.fd-(sb|wn|fp|wfine|pill)/);
    expect(block.replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
  });
});
