// @vitest-environment jsdom
// Task #616 (pack 11): the dashboard heatmap, as reworked by task #748 (the Dashboard developer pack of 16 Dec 2026, §11 and
// 07_market_breadth_and_heatmap_options): scope picker (Yours: My shares, My watchlist · 33 indices · 22 sectors · 58 industries, each with its count
// priced today), four sorts (gain / fall / az / mcap), Grid | List (12 rows + See all), expand (every member), tiles in nine colour steps (--hm1…9),
// held stocks with a ring and a dot, 120 tiles in place (a sector or industry its 100 largest), footer "Nifty 50 · 18 up · 32 down · size-weighted
// −0.27% · ▢ you hold it" and the legend −1.5% … +1.5%; choices remembered (hmScope, hmSort, hmView).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Row } from "../../../lib/screener";
import { LEGEND, SORTS, capCells, foot, hmStep, isHeatScope, symCells, sortFor, tipFor, type HCell } from "../../../lib/fdHeat";
import { SCOPE_GROUPS } from "../../../lib/fdScopes";
import { FD_OWN } from "../../../lib/fdLayout";
import { FdDrawerProvider } from "./Kit";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
// 50 Nifty 50 members: S01 +4.90% down by 0.12 a step; S25 has no move today; 532123 is a BSE-only code with a name. 150 Banks in one industry.
const SYMS = Array.from({ length: 50 }, (_, i) => (i === 44 ? "532123" : `S${String(i + 1).padStart(2, "0")}`));
const move = (i: number) => (i === 24 ? null : Math.round((4.9 - i * 0.12) * 100) / 100);
const ROWS = [
  ...SYMS.map((s, i) => ({ symbol: s, name: s === "532123" ? "Bharat Example Industries Ltd" : `${s} Ltd`, change_pct: move(i), market_cap: 1000 + (50 - i) * 100, price: 100 + i, cls_sector: "Information Technology", cls_industry: "IT - Software" })),
  ...Array.from({ length: 150 }, (_, i) => ({ symbol: `B${i + 1}`, name: `Bank ${i + 1}`, change_pct: i % 2 ? -0.4 : 0.6, market_cap: 10 + i, price: 50, cls_sector: "Financial Services", cls_industry: "Banks" })),
] as unknown as Row[];
let holdings = [{ symbol: "S03", owned: true }, { symbol: "S48", owned: true }, { symbol: "OUTSIDE", owned: true }];
let wlists = [{ id: "main", name: "My watchlist", symbols: ["S02", "B1"] }];
vi.mock("../../../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../../../lib/portfolio")>()), usePortfolio: () => ({ holdings }) }));
vi.mock("../../../lib/watchlist", async (orig) => ({ ...(await orig<typeof import("../../../lib/watchlist")>()), useWatchlist: () => ({ lists: wlists, meta: {} }) }));
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => { if (url === "/api/markets/members") return { indices: { NIFTY50: SYMS, NIFTYIT: SYMS.slice(0, 10) } }; throw new Error("unexpected " + url); } }));
const { HeatBody, HeatTools, heatNote, useHeat, resetHeatPrefs } = await import("./Heat");
function Section({ compact = false, failed = false }: { compact?: boolean; failed?: boolean }) {
  const s = useHeat(failed ? [] : ROWS);
  return <section id="fd-heat" className="fd"><p className="note">{heatNote(s.label, s.total || null)}</p><HeatTools s={s} menu={<a href="/markets">Open</a>} /><HeatBody s={s} loading={false} failed={failed} asOf="2026-12-07" compact={compact} /></section>;
}
const show = (compact = false, failed = false) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><FdDrawerProvider><Section compact={compact} failed={failed} /></FdDrawerProvider></MemoryRouter></QueryClientProvider>);
/** NSE's lists have loaded (no "not loaded yet" line under the tiles). */
const ready = async () => { await screen.findByText("S01"); await waitFor(() => expect(screen.queryByText(/not loaded yet/)).toBeNull()); };
const tiles = (id = "fd-ht-tiles") => [...document.querySelectorAll(`#${id} .hmx-t b`)].map((b) => b.textContent);
const cells = (): HCell[] => ROWS.slice(0, 50).map((r) => ({ symbol: r.symbol, name: r.name!, move: r.change_pct ?? null, cap: r.market_cap ?? 0, price: r.price ?? null, ind: r.cls_industry }));
const scope = () => screen.getAllByRole("combobox", { name: "Scope" })[0];

beforeEach(() => {
  holdings = [{ symbol: "S03", owned: true }, { symbol: "S48", owned: true }, { symbol: "OUTSIDE", owned: true }];
  wlists = [{ id: "main", name: "My watchlist", symbols: ["S02", "B1"] }];
  try { localStorage.clear(); } catch { /* none */ } resetHeatPrefs();
});
afterEach(cleanup);

describe("task #748 §11 · the helpers", () => {
  it("the four sorts with the pack's keys; 115 scopes (the two Yours views and the 113 groups)", () => {
    expect(SORTS.map(([k, l]) => `${k}:${l}`)).toEqual(["gain:Biggest gain first", "fall:Biggest fall first", "az:A to Z", "mcap:Market value"]);
    const n = SCOPE_GROUPS.reduce((a, g) => a + g.options.length, 0);
    expect(n + 2).toBe(115);
    expect(["mine", "wl", "idx:NIFTY50", "sec:Chemicals", "ind:Banks"].every(isHeatScope)).toBe(true);
    expect(isHeatScope("all")).toBe(false);   // "All listed companies" is the breadth card's, not the heatmap's
  });
  it("nine colour steps: 1 up 1.5% or more, 5 flat, 9 down 1.5% or more; the legend runs down to up", () => {
    expect([2, 1, 0.5, 0.1, 0, -0.1, -0.5, -1, -2].map(hmStep)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9]);
    expect([1.5, 0.75, 0.25, 0.05, -0.05, -0.25, -0.75, -1.5].map(hmStep)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    expect(hmStep(null)).toBe(0);
    expect([...LEGEND]).toEqual([9, 8, 7, 6, 5, 4, 3, 2, 1]);
  });
  it("the cap: 120 in place (a sector or industry the 100 largest), taken by market value; the expanded view keeps all", () => {
    const big = Array.from({ length: 200 }, (_, i) => ({ symbol: `X${i}`, name: `X${i}`, move: 0.1, cap: i, price: 1 }));
    const a = capCells(big, "idx:NIFTY500", false);
    expect([a.cells.length, a.total, Math.min(...a.cells.map((c) => c.cap))]).toEqual([120, 200, 80]);
    expect(capCells(big, "ind:Banks", false).cells).toHaveLength(100);
    expect(capCells(big, "sec:Financial Services", true).cells).toHaveLength(200);
  });
  it("A to Z by the name shown; My shares keeps a share outside the universe with an unreadable move; the hover tip", () => {
    expect(sortFor(cells(), "az", (c) => (c.symbol === "532123" ? "Bharat Example" : c.symbol))[0].symbol).toBe("532123");
    expect(symCells(["s03", "OUTSIDE"], ROWS).map((c) => [c.symbol, c.move, c.ind])).toEqual([["S03", 4.66, "IT - Software"], ["OUTSIDE", null, null]]);
    // pack 05 D-05: a BSE-code holding outside the universe keeps its company name from the holdings
    expect(symCells(["526443"], ROWS, new Map([["526443", "Ador Fontech Ltd"]]))[0].name).toBe("Ador Fontech Ltd");
    expect(tipFor({ symbol: "APOLLOHOSP", name: "Apollo", move: 1.37, cap: 137595, price: 1, ind: "Healthcare Services" }, "APOLLOHOSP", true)).toBe("APOLLOHOSP · Healthcare Services · +1.37% · ₹1,37,595 Cr · you hold it");
  });
  it("the footer: up, down, unreadable and the size-weighted move", () => {
    const f = foot(cells());
    expect([f.up, f.down, f.none]).toEqual([40, 9, 1]);
    expect(f.move).toBeCloseTo(2.677, 3);
  });
});

describe("task #748 §11 · the section", () => {
  it("Grid: every member a tile in its colour step, the held ring and dot, a BSE code shown as its name; the footer and legend", async () => {
    show();
    await ready();
    expect(document.querySelector(".note")!.textContent).toBe("Every stock the same size; colour is the day's move · Nifty 50 · 50 stocks");
    expect(tiles()).toHaveLength(50);
    expect(tiles()[0]).toBe("S01");
    const t1 = document.querySelector("#fd-ht-tiles .hmx-t") as HTMLAnchorElement;
    expect(t1.getAttribute("href")).toBe("/stocks/S01");
    expect([t1.dataset.hm, t1.style.background, t1.style.color]).toEqual(["1", "var(--hm1)", "var(--hmf1)"]);
    expect(t1.getAttribute("title")).toBe("S01 · IT - Software · +4.90% · ₹6,000 Cr");
    const held = screen.getByRole("listitem", { name: "S03 +4.66%, you hold it" });
    expect(held.className).toContain("fd-ht-held");
    expect(held.querySelector(".fd-ht-hd > .fd-ht-dot")).toBeTruthy();
    expect(held.getAttribute("title")).toMatch(/· you hold it$/);
    expect(screen.getByRole("listitem", { name: /^Bharat Example/ }).getAttribute("href")).toBe("/stocks/532123");
    expect(screen.getByRole("listitem", { name: "S25 move not readable" }).className).toContain("nm");
    const ft = document.querySelector(".fd-ht-ft")!.textContent!;
    expect(ft).toMatch(/^Nifty 50 · 40 up · 9 down · 1 not readable · size-weighted \+2\.68% · 7 Dec close · you hold it−1\.5%\s+\+1\.5%$/);
    expect([...document.querySelectorAll<HTMLElement>(".fd-ht-lg i")].map((i) => i.style.background)).toEqual([9, 8, 7, 6, 5, 4, 3, 2, 1].map((k) => `var(--hm${k})`));
  });
  it("the scope picker: Yours (My shares, My watchlist), then the pack's groups, each with its count priced today", async () => {
    show();
    await ready();
    const sel = scope();
    expect([...sel.querySelectorAll("optgroup")].map((g) => [g.label, g.children.length])).toEqual([["Yours", 2], ...SCOPE_GROUPS.map((g) => [g.group, g.options.length])]);
    const opts = within(sel).getAllByRole("option").map((o) => o.textContent);
    expect(opts.slice(0, 3)).toEqual(["My shares (2)", "My watchlist (2)", "Nifty 50 (49)"]);
    expect(opts).toContain("Nifty IT (10)");
    expect(opts).toContain("Banks (150)");
    expect(opts).toHaveLength(115);
  });
  it("scope and sort change the tiles and are remembered (hmScope, hmSort, hmView)", async () => {
    show();
    await ready();
    fireEvent.change(screen.getByRole("combobox", { name: "Sort tiles" }), { target: { value: "fall" } });
    expect(tiles()[0]).toBe("S50");
    expect(tiles()[49]).toBe("S25");   // a stock without a move goes last
    fireEvent.change(scope(), { target: { value: "idx:NIFTYIT" } });
    expect(tiles()).toHaveLength(10);
    expect(document.querySelector(".note")!.textContent).toBe("Every stock the same size; colour is the day's move · Nifty IT · 10 stocks");
    fireEvent.change(scope(), { target: { value: "mine" } });
    expect(tiles()).toEqual(["S48", "S03", "OUTSIDE"]);
    expect(document.querySelectorAll(".fd-ht-held")).toHaveLength(0);   // My shares: every tile is held, so no ring
    fireEvent.change(scope(), { target: { value: "wl" } });
    expect(tiles()).toEqual(["B1", "S02"]);
    expect(JSON.parse(localStorage.getItem("fd748-hm")!)).toEqual({ hmScope: "wl", hmSort: "fall", hmView: "grid" });
  });
  it("a big industry shows its 100 largest in place and says so; the expanded view shows all 150", async () => {
    show();
    await ready();
    fireEvent.change(scope(), { target: { value: "ind:Banks" } });
    expect(tiles()).toHaveLength(100);
    expect(document.querySelector(".fd-ht-ft")!.textContent).toContain("largest 100 of 150 by market value (all 150 in the expanded view)");
    expect(document.querySelector(".note")!.textContent).toContain("Banks · 150 stocks");
    fireEvent.click(screen.getByRole("button", { name: "Expand Heatmap" }));
    const d = await screen.findByTestId("fd-drawer");
    expect(d.querySelector(".fd-drw-wide")).toBeTruthy();
    expect(tiles("fd-ht-tiles-m")).toHaveLength(150);
    fireEvent.change(within(d).getByRole("combobox", { name: "Scope" }), { target: { value: "idx:NIFTYIT" } });   // the panel's own picker moves the section too
    expect(tiles("fd-ht-tiles-m")).toHaveLength(10);
    expect(tiles()).toHaveLength(10);
  });
  it("List: Stock | Industry | Today | Market value, 12 rows, then See all opens every row", async () => {
    show();
    await ready();
    fireEvent.click(screen.getByRole("button", { name: "List" }));
    expect(screen.getByRole("button", { name: "List" }).getAttribute("aria-pressed")).toBe("true");
    expect([...document.querySelectorAll("#fd-ht-list thead th")].map((t) => t.textContent)).toEqual(["Stock", "Industry", "Today", "Market value"]);
    expect(document.querySelectorAll("#fd-ht-list tbody tr")).toHaveLength(12);
    expect([...document.querySelectorAll("#fd-ht-list tbody tr")[0].querySelectorAll("td")].map((t) => t.textContent)).toEqual(["S01", "IT - Software", "+4.90%", "₹6,000 Cr"]);
    expect(screen.getByText("S03").closest("td")!.textContent).toBe("S03Held");
    fireEvent.click(screen.getByRole("button", { name: "See all 50" }));
    const d = await screen.findByTestId("fd-drawer");
    expect(d.querySelectorAll("#fd-ht-list-m tbody tr")).toHaveLength(50);
  });
  it("Compact keeps every tile (smaller), nothing removed", async () => {
    show(true);
    await ready();
    expect(tiles()).toHaveLength(50);
    expect(document.querySelector(".fd-ht.fd-ht-c")).toBeTruthy();
  });
  it("a failed prices load says so, instead of an empty index", async () => {
    show(false, true);
    expect(await screen.findByText("Today's prices could not be loaded.")).toBeTruthy();
    expect(document.querySelectorAll(".fd-ht-tile")).toHaveLength(0);
  });
  it("the site heatmap's old choice carries over on a first visit", async () => {
    localStorage.setItem("fl-hm", JSON.stringify({ idx: "it", sort: "dn", view: "list" })); resetHeatPrefs();
    show();
    await screen.findByText("S10");
    expect((scope() as HTMLSelectElement).value).toBe("idx:NIFTYIT");
    expect((screen.getByRole("combobox", { name: "Sort tiles" }) as HTMLSelectElement).value).toBe("fall");
    expect(screen.getByRole("button", { name: "List" }).getAttribute("aria-pressed")).toBe("true");
  });
});

describe("task #748 §11 · wiring and styles", () => {
  it("a full card that replaces the old Index heatmap card; the line counts every member", () => {
    expect([...FD_OWN.heat!]).toEqual(["heatmap"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "heat" && <HeatBody s={heat} loading={loadingRows} failed={uni.isError && !rows.length} asOf={priceOn} compact={L.density === "compact"} />}');
    expect(dash).toContain("heat: heatNote(heat.label, heat.total || null)");
    expect(dash.indexOf("const heat = useHeat(rows, false, heatNames);")).toBeLessThan(dash.indexOf("if (!ready) return"));
  });
  it("its rules sit under .fd and are fd-ht- prefixed, with no raw colours; tiles min 98 / 64 px, Compact 86 / 58", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 11): Index heatmap"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.trim().startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(20);
    for (const r of rules) for (const sel of r.split("{")[0].split(",")) expect(sel.trim(), sel).toMatch(/^\.fd \.fd-ht/);
    expect(block).not.toMatch(/#[0-9a-f]{3,6}\b/i);
    for (const px of [98, 64, 86, 58]) expect(block).toContain(`minmax(${px}px, 1fr)`);
    expect(block).toContain("box-shadow: inset 0 0 0 2px var(--ink)");
  });
});
