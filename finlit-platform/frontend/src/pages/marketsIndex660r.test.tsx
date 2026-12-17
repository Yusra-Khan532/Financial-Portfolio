// @vitest-environment jsdom
// Task #660 part R, Market events & index (/premium/markets), the signed-in views checked with fixtures: 21-i (the shared i on the Indices table's P/E
// column) and 21-2 (an index's points move keeps its sign: "−691.50", never "691.50" or a hyphen, through the site's number formatter); and 21-ph1 (on a
// phone the announcement cards are shorter and "Open" / "Export CSV" are 44 px to tap).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { IndexRow } from "../lib/indices";
import { InfoProvider } from "../components/Info";

const row = (code: string, name: string, changePct: number, points: number, pe: number | null): IndexRow => ({ code, name, group: "Broad market", exchange: "NSE",
  close: 25000, changePct, points, open: null, high: 25100, low: 24900, pe, pb: 3.2, divYield: 1.2, date: "2026-12-17" });
const ITEMS = vi.hoisted(() => [] as IndexRow[]);
vi.mock("../lib/indices", async (orig) => ({ ...(await orig<typeof import("../lib/indices")>()),
  useIndices: () => ({ data: { items: ITEMS, key: ITEMS.map((r) => r.code), asOf: "2026-12-17", marketOpen: false }, isLoading: false, isError: false, error: null, refetch: vi.fn(), dataUpdatedAt: 0 }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: vi.fn(async () => ({ ready: false, items: [] })) }));
import { IndexPrices } from "./marketsIndex";

afterEach(cleanup);
const draw = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><InfoProvider><IndexPrices open={vi.fn()} big={false} /></InfoProvider></MemoryRouter></QueryClientProvider>);
const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");

describe("task #660 R: Market events & index (signed-in views, checked with fixtures)", () => {
  it("21-2: a fall in points keeps its minus sign (U+2212) on the tile and in the Points column; a rise keeps its plus", () => {
    ITEMS.splice(0, ITEMS.length, row("NIFTY", "NIFTY 50", 0.39, 240.6, 22.1), row("BANKEX", "BSE BANKEX", -2.1, -691.5, 15.2), row("INDVIX", "INDIA VIX", -2.85, -0.42, null));
    draw();
    const tiles = [...document.querySelectorAll(".pm-heat .pm-tile")].map((t) => t.textContent!);
    expect(tiles.find((t) => t.includes("2.10%"))).toContain("(−691.50)");
    expect(tiles.find((t) => t.includes("0.39%"))).toContain("(+240.60)");
    expect(tiles.join(" ")).not.toMatch(/\(\d|\(-/);   // never a bare number or a hyphen for a fall
    fireEvent.click(screen.getByRole("button", { name: /Columns/ })); fireEvent.click(screen.getByRole("option", { name: /^Today/ }));
    const pts = [...document.querySelectorAll('td[data-l="Points"]')].map((t) => t.textContent);
    expect(pts).toEqual(expect.arrayContaining(["−691.50", "+240.60", "−0.42"]));
  });
  it("21-i: the P/E column header carries the shared i with the row's words", () => {
    ITEMS.splice(0, ITEMS.length, row("NIFTY", "NIFTY 50", 0.39, 240.6, 22.1));
    draw();
    const th = [...document.querySelectorAll("table.mk-ixt thead th")].find((h) => h.textContent!.startsWith("P/E") && !h.textContent!.includes("against"))!;
    fireEvent.click(th.querySelector("button.info")!);
    expect(screen.getByRole("tooltip").textContent).toContain("Price ÷ earnings for the whole index.");
  });
  it("21-ph1: phone announcement cards put the company and time on one line and the document beside the category; links 44 px", () => {
    const c = css("styles/market-events.css");
    expect(c).toMatch(/\.mke \.mk-tw table\.mk-ann td\[data-l="When"\] \{ grid-column: 2; grid-row: 1;/);
    expect(c).toMatch(/\.mke \.mk-tw table\.mk-stack td a \{ display: inline-flex; align-items: center; min-height: 44px;/);
    expect(c).toMatch(/\.mke \.mk-tools \.alx-link \{ display: inline-flex; align-items: center; min-height: var\(--ui-ctl-h, 44px\); \}/);
  });
});
