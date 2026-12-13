// @vitest-environment jsdom
// The Ready-made screens strip on Basic and Advanced. Task #243 (screeners update pack v4, 18 Nov 2026), section R, which replaces task #64's N-38 strip:
// one header row; every tab in view in two groups (FEATURED, gold and crowned; MORE); compact cards with the name and one line of figures.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../../../lib/ui", () => ({ useUI: () => ({ upgrade: vi.fn(), has: () => true, toast: vi.fn() }) }));
import { ScreensStrip, closeDay, figureText } from "./ScreensStrip";
import { usePresetRoute } from "./usePresetRoute";

const P = (id: string, name: string, group: string, o = {}) => ({ id, name, group, cardText: name + " text", count: 25, asOf: "2026-11-12", status: "live", blockedReason: null, chips: [], howItWorks: [], locked: false, figure: "FinLit Prism", ...o });
const F = (pairs: [string, number | null][]) => pairs.map(([name, value]) => ({ symbol: name.toUpperCase().replace(/\s/g, ""), name, value }));
const LIST = { asOf: "2026-11-17", tab: "advanced", groups: [
  { id: "top-rated", name: "Top rated", featured: true, presets: [
    P("t-large", "Top 10 large caps", "top-rated", { top10: true, count: 131, listText: "Top 10 of 131 that pass", joined: 3, first: F([["Indrav Infotech", 90]]) }),
    P("both", "Strong on both", "top-rated", { count: 71, joined: 0 })] },
  { id: "trend", name: "Momentum", featured: true, presets: [P("up", "Momentum leaders", "trend", { count: 153, joined: 9 }), P("near", "Near 52-week high", "trend", { count: 102, joined: 4 })] },
  { id: "growth", name: "Growth", featured: true, presets: [P("gl", "Growth leaders", "growth", { count: 233 })] },
  { id: "themes", name: "Themes", featured: true, presets: [P("th", "Sector themes in play", "themes", { count: 3, listText: "3 industries · 15 companies" })] },
  { id: "setups", name: "Setups", presets: [P("nh", "Just under the 52-week high", "setups", { figure: "From 52-week high", count: 12, joined: 4 })] },
  { id: "chart-patterns", name: "Chart patterns", presets: Array.from({ length: 11 }, (_, i) => P("cp" + i, "Pattern " + i, "chart-patterns", { count: 10 + i })) },
  { id: "top-gainers", name: "Top gainers", presets: [P("g1", "Top gainers: Today", "top-gainers", { figure: "Since it joined", count: 20 })] },
  { id: "safety", name: "Safety", presets: [P("cl", "Caution list", "safety", { count: 219 })] },
] };
let body: unknown = LIST;
beforeEach(() => { body = LIST; vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response)); });
afterEach(cleanup);
const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.search}</output>; };
const Strip = () => { const r = usePresetRoute(); return <ScreensStrip route={r} />; };
const mount = (qs = "") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Strip /><Where /></MemoryRouter></QueryClientProvider>);
const tabNames = (el: HTMLElement) => within(el).getAllByRole("tab").map((t) => t.textContent!.replace(/\d+(New)?$/, "").trim());

describe("Ready-made screens strip (task #243, pack R)", () => {
  it("R1: one header row in the pack's words; no crown block and (task #504) no update pill", async () => {
    mount();
    await screen.findAllByRole("tab");
    const strip = screen.getByRole("region", { name: "Ready-made screens" });
    expect(within(strip).getByRole("heading", { name: "Ready-made screens" })).toBeTruthy();
    // task #555 (A1): no group is open at first, so the line says what a group click does
    expect(strip.querySelector(".rms-hd p")!.textContent).toBe("Lists FinLit builds after every close. Pick a group and its first list opens below.");
    expect(strip.querySelector(".rms-upd")).toBeNull();   // task #504 (S9): the close is said once, in the page's status line
    expect(strip.querySelector(".rms-cw")).toBeNull();
  });

  it("R2 (task #325 D2, file 25 row 9): every tab in one row, the featured first (crowned, light gold) in the pack's order, no Featured / More labels; task #555 (A1): no group open at first", async () => {
    mount();
    await screen.findAllByRole("tab");
    const row = document.querySelector<HTMLElement>(".rms-tabs")!;
    expect(row.className).toContain("rms-tabs1");
    expect(row.querySelector(".rms-tgrp, .rms-tlab")).toBeNull();
    expect(tabNames(row)).toEqual(["Top rated", "Momentum", "Growth", "Themes", "Setups", "Chart patterns", "Top gainers", "Safety"]);
    const tabs = within(row).getAllByRole("tab");
    // task #542 (item 9): no crown on any tab; the featured ones keep their gold frame (is-feat)
    for (const t of tabs.slice(0, 4)) { expect(t.className).toContain("is-feat"); expect(t.querySelector(".rms-shine, .rms-crown, svg")).toBeNull(); }
    for (const t of tabs.slice(4)) { expect(t.className).not.toContain("is-feat"); expect(t.querySelector(".rms-shine")).toBeNull(); }
    expect(tabs.map((t) => t.getAttribute("aria-selected"))).toEqual(tabs.map(() => "false"));
    expect(document.querySelector(".rms-cards")).toBeNull();
    expect(document.body.textContent).not.toMatch(/Trend|New highs|Featured/);
  });

  it("R3, task #542 (items 9 and 46) and #555 (A2): each card is its name and a pill; no count line, Top 10 tag or crown; 'NN pass' on the card's one line (task #659, A5); the featured cards are framed in gold", async () => {
    mount();
    fireEvent.click(await screen.findByRole("tab", { name: /Top rated/ }));
    const top = (await screen.findByText("Top 10 large caps")).closest("button")!;
    expect(top.className).toContain("is-feat"); expect(top.className).not.toContain("is-top10");
    expect(top.querySelector(".rms-m, .rms-tag, .rms-crown, .rms-shine")).toBeNull();
    expect(top.getAttribute("title")).toBe("Top 10 large caps text");   // the screen's own text is still on the card
    const pill = top.querySelector(".rms-go.fl-cta")!;
    expect(pill.getAttribute("aria-hidden")).toBe("true");
    expect([...pill.children].map((c) => [c.className, c.textContent])).toEqual([["fl-cta-o", "Open list"], ["fl-cta-s", "Showing"], ["fl-cta-a", "→"]]);
    // task #659 (A5): the card is its title, then one line with "NN pass" and what a click does
    const both = screen.getByText("Strong on both").closest("button")!;
    expect(both.querySelector(".fl-cline .fl-pass")!.textContent).toMatch(/^\d+ pass$/);
    expect(both.textContent).not.toMatch(/companies/);
    fireEvent.click(screen.getByRole("tab", { name: /Momentum/ }));
    expect(screen.getByText("Momentum leaders").closest("button")!.querySelector(".fl-cta-o")!.textContent).toBe("Open list");
    fireEvent.click(screen.getByRole("tab", { name: /Safety/ }));
    expect(screen.getByText("Caution list").closest("button")!.className).not.toContain("is-feat");
    expect(document.querySelector(".rms-pv, .rms-start, .rms-star, .rms-rib, .rms-cbadge")).toBeNull();   // no First 3, Start here, star or badge block
  });

  it("R4: a tab shows every one of its cards: Chart patterns shows all 11", async () => {
    mount();
    fireEvent.click(await screen.findByRole("tab", { name: /Chart patterns/ }));
    expect(screen.getByRole("tabpanel").querySelectorAll(".rms-card")).toHaveLength(11);
    expect(screen.queryByRole("button", { name: /Show all/ })).toBeNull();
  });

  it("the open screen's card is marked (is-on, aria-pressed; task #555: its pill says Showing)", async () => {
    mount("?preset=both");
    fireEvent.click((await screen.findByText("Top 10 large caps")).closest("button")!);
    expect(screen.getByTestId("loc").textContent).toContain("preset=t-large");
    cleanup();
    mount("?preset=up");
    const card = (await screen.findByText("Momentum leaders")).closest("button")!;
    expect(screen.getByRole("tab", { name: /Momentum/ }).getAttribute("aria-selected")).toBe("true");   // its group opens
    expect(card.className).toContain("is-on"); expect(card.getAttribute("aria-pressed")).toBe("true");
    expect(card.querySelector(".fl-cta-s")!.textContent).toBe("Showing");
    expect(document.querySelector(".rms-cards")!.className).not.toContain("fl-lit");   // a link to a list does not light the cards up
  });

  it("a card below the plan shows a lock and says 'Part of Gold' to a screen reader; a list not built yet shows no figure (task #542)", async () => {
    body = { ...LIST, groups: [{ id: "top-rated", name: "Top rated", featured: true, presets: [P("t", "Top 10 large caps", "top-rated", { top10: true, count: null }), P("l", "Strong on both", "top-rated", { locked: true, count: null })] }] };
    mount("?preset=t");
    const unbuilt = (await screen.findByText("Top 10 large caps")).closest("button")!;
    expect(unbuilt.querySelector(".sr")!.textContent).toBe("Built after the close"); expect(unbuilt.getAttribute("title")).toBe("Built after the close. Top 10 large caps text");
    const locked = screen.getByText("Strong on both").closest("button")!;
    expect(locked.querySelector(".sr")!.textContent).toBe("Part of Gold");   // task #283: the screens are on FinLit Prism
    expect(locked.querySelector("svg.rms-lock")).toBeTruthy(); expect(locked.textContent).not.toContain("→");
  });

  it("formats each figure and day as the lists show them", () => {
    expect(closeDay("2026-11-12")).toBe("12 Nov");
    expect(closeDay(null)).toBeNull();
    expect(figureText("From 52-week high", 0.02)).toEqual({ t: "at high", up: true });
    expect(figureText("From 52-week high", 2.4).t).toBe("−2.4%");
    expect(figureText("Since it joined", 4.8)).toEqual({ t: "+4.8%", up: true });
    expect(figureText("FinLit Prism", 81.6).t).toBe("82");
  });

  it("no shining crown (task #542 R3); featured tabs are light gold, never black; cards are 58 px on an auto-fill grid", () => {
    const css = readFileSync(resolve(process.cwd(), "src/styles/readyScreens.css"), "utf8");
    expect(css).not.toMatch(/rms-sweep|rms-glow|\.rms-shine/);
    expect(css).toMatch(/\.rms-tab\.is-feat \{ background: linear-gradient\(180deg, #FFFBF2, #F7E9C2\); color: #3D2C06;/);
    expect(css).toMatch(/\.rms-cards \{ display: grid; grid-template-columns: repeat\(auto-fill, minmax\(228px, 1fr\)\);/);
    expect(css).toMatch(/\.rms-card \{[^}]*min-height: 58px;/);
    expect(css).toMatch(/\.rms-tabs \{ display: flex; flex-wrap: wrap;/);                   // wraps: nothing scrolls sideways
    const src = readFileSync(resolve(process.cwd(), "src/components/screener/presets/ScreensStrip.tsx"), "utf8").split("\n").filter((l) => !l.trim().startsWith("//")).join("\n");
    expect(src).not.toMatch(/\b(best|top picks?|buy|winners?)\b/i);
  });
});
