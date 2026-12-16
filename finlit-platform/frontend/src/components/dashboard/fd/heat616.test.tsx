// @vitest-environment jsdom
// Task #616 (pack 11): Index heatmap. README: Index picker (14 indices), Sort (biggest gain first…), Grid · List. Grid: every stock the same size,
// coloured by the day's move, dot on stocks you hold, BSE codes shown as names. Compact and phone: top 10 and bottom 10 with "Show all 50". List: two
// columns, 16 rows then "Show all 50 stocks". Footer: up/down count, weighted move, legend. qa: index and sort pickers; Grid/List; folds on phone and
// Compact; holdings dot.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Row } from "../../../lib/screener";
import { MORE, PACK14, SORTS, barPx, fold, foot, listPairs, mineCells, sortFor } from "../../../lib/fdHeat";
import { ALL, moveColour, type Cell } from "../heatmapLogic";
import { FD_OWN } from "../../../lib/fdLayout";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
// 50 Nifty 50 members: S01 +4.90% down to S50 −0.00%…; S25 has no move today; 532123 is a BSE-only code with a name.
const SYMS = Array.from({ length: 50 }, (_, i) => (i === 44 ? "532123" : `S${String(i + 1).padStart(2, "0")}`));
const move = (i: number) => (i === 24 ? null : Math.round((4.9 - i * 0.12) * 100) / 100);
const ROWS = SYMS.map((s, i) => ({ symbol: s, name: s === "532123" ? "Bharat Example Industries Ltd" : `${s} Ltd`, change_pct: move(i), market_cap: 1000 + (50 - i) * 100, price: 100 + i } as unknown as Row));
let holdings = [{ symbol: "S03", owned: true }, { symbol: "S48", owned: true }, { symbol: "OUTSIDE", owned: true }];
vi.mock("../../../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../../../lib/portfolio")>()), usePortfolio: () => ({ holdings }) }));
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => { if (url === "/api/markets/members") return { indices: { NIFTY50: SYMS, NIFTYIT: SYMS.slice(0, 10) } }; throw new Error("unexpected " + url); } }));
const { HeatBody, HeatTools, heatNote, useHeat } = await import("./Heat");
function Section({ compact = false, failed = false }: { compact?: boolean; failed?: boolean }) {
  const s = useHeat(failed ? [] : ROWS);
  return <section id="fd-heat"><p className="note">{heatNote(s.label, s.cells.length || null)}</p><HeatTools s={s} menu={<a href="/markets">Open</a>} /><HeatBody s={s} loading={false} failed={failed} asOf="2026-12-07" compact={compact} /></section>;
}
const show = (compact = false, failed = false) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Section compact={compact} failed={failed} /></MemoryRouter></QueryClientProvider>);
/** NSE's lists have loaded (no "not loaded yet" line under the tiles). */
const ready = async () => { await screen.findByText("S01"); await waitFor(() => expect(screen.queryByText(/not loaded yet/)).toBeNull()); };
const tiles = () => [...document.querySelectorAll("#fd-ht-tiles .hmx-t b")].map((b) => b.textContent);
const cells = (): Cell[] => ROWS.map((r) => ({ symbol: r.symbol, name: r.name!, move: r.change_pct ?? null, cap: r.market_cap ?? 0, price: r.price ?? null }));

beforeEach(() => { holdings = [{ symbol: "S03", owned: true }, { symbol: "S48", owned: true }, { symbol: "OUTSIDE", owned: true }]; try { localStorage.clear(); } catch { /* none */ } });
afterEach(cleanup);

describe("task #616 pack 11 · the helpers", () => {
  it("the picker: the pack's 14 indices in its order, then the site's others; three sorts, then Market value", () => {
    expect(PACK14).toHaveLength(14);
    expect(PACK14.map((id) => ALL.find((x) => x.id === id)!.label)).toEqual(["Nifty 50", "Nifty Next 50", "Nifty Midcap 50", "Nifty Midcap Select", "Nifty Smallcap 50", "Nifty Bank", "Nifty IT",
      "Nifty Auto", "Nifty Pharma", "Nifty FMCG", "Nifty Metal", "Nifty Financial Services", "Nifty Realty", "Nifty PSU Bank"]);
    expect(MORE.length + 14).toBe(ALL.length);
    expect(SORTS.map(([, l]) => l)).toEqual(["Biggest gain first", "Biggest fall first", "A to Z", "Market value"]);
  });
  it("the fold: top 10, the count between, bottom 10, only above 20 stocks", () => {
    const f = fold(cells(), true);
    expect([f.head.length, f.gap, f.tail.length]).toEqual([10, 30, 10]);
    expect(fold(cells().slice(0, 20), true).gap).toBe(0);
    expect(fold(cells(), false).head).toHaveLength(50);
  });
  it("the list: two columns read down then across, 16 until Show all", () => {
    const l = listPairs(cells(), 16);
    expect(l.pairs).toHaveLength(8); expect(l.more).toBe(34);
    expect([l.pairs[0][0].symbol, l.pairs[0][1]!.symbol, l.pairs[7][1]!.symbol]).toEqual(["S01", "S09", "S16"]);
    expect(listPairs(cells().slice(0, 3), 16).pairs[1]).toEqual([cells()[1], null]);
    expect([barPx(5.38), barPx(-0.19), barPx(null)]).toEqual([60, 2, 0]);
  });
  it("A to Z goes by the name shown; My shares keeps a share outside the universe with an unreadable move", () => {
    const az = sortFor(cells(), "az", (c) => (c.symbol === "532123" ? "Bharat Example" : c.symbol)).map((c) => c.symbol);
    expect(az[0]).toBe("532123");
    expect(mineCells(["s03", "OUTSIDE"], ROWS)).toEqual([{ symbol: "S03", name: "S03 Ltd", move: 4.66, cap: 5800, price: 102 }, { symbol: "OUTSIDE", name: "OUTSIDE", move: null, cap: 0, price: null }]);
  });
  it("the footer: up, down and the weighted move for an index; the plain average for My shares", () => {
    const f = foot(cells(), false);
    expect([f.up, f.down, f.none, f.how]).toEqual([40, 9, 1, "move weighted by market value"]);
    expect(f.move).toBeCloseTo(2.677, 3);   // Σ move × cap ÷ Σ cap over the 49 with a move
    const m = foot(mineCells(["S03", "OUTSIDE"], ROWS), true);
    expect([m.move, m.how, m.none]).toEqual([4.66, "average move of your shares", 1]);
  });
});

describe("task #616 pack 11 · the section", () => {
  it("Grid: every stock the same tile, coloured by its move, the holdings dot, a BSE code shown as its name; the footer and legend", async () => {
    show();
    await ready();
    expect(document.querySelector(".note")!.textContent).toBe("Every stock the same size; colour is the day's move · Nifty 50 · 50 stocks");
    expect(tiles()).toHaveLength(50);
    expect(tiles()[0]).toBe("S01");
    const t1 = document.querySelector("#fd-ht-tiles .hmx-t") as HTMLAnchorElement;
    expect(t1.getAttribute("href")).toBe("/stocks/S01");
    const ref = document.createElement("div"); ref.style.background = moveColour(4.9);
    expect(t1.style.background).toBe(ref.style.background);
    expect(t1.getAttribute("title")).toBe("S01 (S01 Ltd): +4.90% at the 7 Dec close · open the company report");
    const held = screen.getByRole("listitem", { name: "S03 +4.66%, you hold it" });
    expect(held.querySelector(".fd-ht-dot")).toBeTruthy();
    expect(screen.getByRole("listitem", { name: /^Bharat Example/ }).getAttribute("href")).toBe("/stocks/532123");
    expect(screen.getByRole("listitem", { name: "S25 move not readable" }).className).toContain("nm");
    const ft = document.querySelector(".fd-ht-ft")!.textContent!;
    expect(ft).toMatch(/^40 up · 9 down · 1 not readable · move weighted by market value \+2\.68% · 7 Dec close · ● you hold it−2%\s+\+2%$/);
    expect(document.querySelectorAll(".fd-ht-lg i")).toHaveLength(7);
  });
  it("the index and sort pickers change the tiles", async () => {
    show();
    await ready();
    fireEvent.change(screen.getByRole("combobox", { name: "Sort tiles" }), { target: { value: "dn" } });
    expect(tiles()[0]).toBe("S50");
    expect(tiles()[49]).toBe("S25");   // a stock without a move goes last
    fireEvent.change(screen.getByRole("combobox", { name: "Index" }), { target: { value: "it" } });
    expect(tiles()).toHaveLength(10);
    expect(document.querySelector(".note")!.textContent).toBe("Every stock the same size; colour is the day's move · Nifty IT · 10 stocks");
    fireEvent.change(screen.getByRole("combobox", { name: "Index" }), { target: { value: "mine" } });
    expect(tiles()).toEqual(["S48", "S03", "OUTSIDE"]);   // biggest fall first; a share without a move last
    expect(document.querySelector(".fd-ht-ft")!.textContent).toContain("average move of your shares");
    expect(JSON.parse(localStorage.getItem("fl-hm")!)).toMatchObject({ idx: "mine", sort: "dn", view: "grid" });
  });
  it("the Index picker lists My shares, the pack's 14 and More indices", async () => {
    show();
    await ready();
    const sel = screen.getByRole("combobox", { name: "Index" });
    expect(within(sel).getAllByRole("option")[0].textContent).toBe("My shares");
    expect([...sel.querySelectorAll("optgroup")].map((g) => [g.label, g.children.length])).toEqual([["Indices", 14], ["More indices", MORE.length]]);
  });
  it("Compact folds to the top 10 and bottom 10 with Show all 50, and back", async () => {
    show(true);
    await ready();
    expect(tiles()).toHaveLength(20);
    expect(screen.getByText(/30 more in between/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show all 50" }));
    expect(tiles()).toHaveLength(50);
    fireEvent.click(screen.getByRole("button", { name: "Show fewer" }));
    expect(tiles()).toHaveLength(20);
  });
  it("List: two columns of stock, move and bar; 16 then Show all 50 stocks", async () => {
    show();
    await ready();
    fireEvent.click(screen.getByRole("button", { name: "List" }));
    expect(screen.getByRole("button", { name: "List" }).getAttribute("aria-pressed")).toBe("true");
    expect([...document.querySelectorAll(".fd-ht-t thead th")].map((t) => t.textContent)).toEqual(["Stock", "Move", "Size of the move", "Stock", "Move", "Size of the move"]);
    expect(document.querySelectorAll(".fd-ht-t tbody tr")).toHaveLength(8);
    expect([...document.querySelectorAll(".fd-ht-t tbody tr")[0].querySelectorAll("td")].map((t) => t.textContent)).toEqual(["S01", "+4.90%", "", "S09", "+3.94%", ""]);
    expect(screen.getByText("S03").closest("td")!.textContent).toBe("S03●, you hold it");
    fireEvent.click(screen.getByRole("button", { name: "Show all 50 stocks ▾" }));
    expect(document.querySelectorAll(".fd-ht-t tbody tr")).toHaveLength(25);
    fireEvent.click(screen.getByRole("button", { name: "Show fewer ▴" }));
    expect(document.querySelectorAll(".fd-ht-t tbody tr")).toHaveLength(8);
  });  it("a failed prices load says so, instead of an empty index", async () => {
    show(false, true);
    expect(await screen.findByText("Today's prices could not be loaded.")).toBeTruthy();
    expect(screen.queryByText(/No traded stocks/)).toBeNull();
    expect(document.querySelectorAll(".fd-ht-tile")).toHaveLength(0);
  });
  it("the held dot sits beside the name, outside the part that can be cut short", async () => {
    show();
    await ready();
    const tile = screen.getByText("S03").closest("a")!;
    expect(tile.querySelector(".fd-ht-hd > b")!.textContent).toBe("S03");
    expect(tile.querySelector(".fd-ht-hd > .fd-ht-dot")).toBeTruthy();
  });
});

describe("task #616 pack 11 · wiring and styles", () => {
  it("a full card that replaces the old Index heatmap card", () => {
    expect([...FD_OWN.heat!]).toEqual(["heatmap"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "heat" && <HeatBody s={heat} loading={loadingRows} failed={uni.isError && !rows.length} asOf={priceOn} compact={L.density === "compact"} />}');
    expect(dash).toContain('heat: heatNote(heat.label, heat.cells.length || null)');   // task #748: the line shows on the folded section (sums)
    expect(dash.indexOf("const heat = useHeat(rows);")).toBeLessThan(dash.indexOf("if (!ready) return"));
  });
  it("its rules sit under .fd and its classes are fd-ht- prefixed (the tiles reuse the site's .hmx tile), with no raw colours", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 11): Index heatmap"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.trim().startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(20);
    for (const r of rules) for (const sel of r.split("{")[0].split(",")) expect(sel.trim(), sel).toMatch(/^\.fd \.fd-ht/);
    expect(block).not.toMatch(/#[0-9a-f]{3,6}\b/i);
  });
});
