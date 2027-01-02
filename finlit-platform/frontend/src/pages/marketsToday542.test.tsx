// @vitest-environment jsdom
// Task #542, items 19, 39 and 20 (M19, M39, M20, 5 Dec 2026):
//   19. "Markets today (/markets). Use the standard page header card and page width. Market mood: use the current Sector Pulse counts (38 industries), not 19 sectors."
//   39. "The page is a 760 px column while every other app page uses the full width." Decided: the standard width, two columns on a wide screen.
//   20. "Ticker tape (div.tape): on every market page or none." Markets today, the Markets tab, had none while the menu's Markets pages had it.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const board = vi.hoisted(() => ({ asked: [] as string[] }));
const rows = (n: number, washout: number) => Array.from({ length: n }, (_, i) => ({ name: `Industry ${i + 1}`, state: i < washout ? "Washout" : i === washout ? "Thrust C" : "Confirmed" }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()),
  useSectorsOpen: () => true,
  useSectorBoard: (show: string) => { board.asked.push(show); const r = show === "industries" ? rows(38, 11) : rows(19, 6);
    return { isLoading: false, data: { rows: r, counts: { Washout: r.filter((x) => x.state === "Washout").length, "Thrust C": 1, Confirmed: r.length - r.filter((x) => x.state === "Washout").length - 1 }, date: "2026-12-04", date_label: "4 Dec" } }; } }));
vi.mock("../lib/indices", () => ({ useIndices: () => ({ data: { asOf: "2026-12-04", marketOpen: false, key: ["NIF50"], items: [{ code: "NIF50", name: "NIFTY 50", close: 25698.9, changePct: 0.2, date: "2026-12-04" }] }, isLoading: false, isError: false }) }));
vi.mock("../lib/markets", () => ({ useLevels: () => ({ data: { rows: [] }, isLoading: false }) }));
vi.mock("../lib/flows", () => ({ useFlows: () => ({ isLoading: false, data: null }) }));
vi.mock("../lib/ipo", () => ({ useIpos: () => ({ isLoading: false, data: [] }) }));
vi.mock("../lib/resultsCalendar", () => ({ useResultsCalendar: () => ({ isLoading: false, data: { days: [] } }) }));
vi.mock("../lib/feed", () => ({ useFeed: () => ({ isLoading: false, data: [] }) }));
import { MarketsToday } from "./MarketsToday";
import { showsTape } from "../lib/nav";

const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
beforeEach(() => { board.asked = []; vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ rows: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const draw = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/markets"]}><MarketsToday /></MemoryRouter></QueryClientProvider>);

describe("task #542: Markets today", () => {
  it("item 19: the standard page header card (one h1, the card, the close it shows)", () => {
    draw();
    const h1 = screen.getByRole("heading", { level: 1 });
    expect(h1.textContent).toBe("Markets today");
    expect(h1.closest(".ph")).not.toBeNull();
    expect(document.querySelector(".mkt-hello")).toBeNull();
    expect(document.querySelector(".ph")!.textContent).toContain("Close, 4 Dec");
  });
  it("item 19: Market mood counts Sector Pulse's industries (38), not the 19-sector view", () => {
    draw();
    expect(board.asked.every((s) => s === "industries")).toBe(true);
    expect(screen.getByText("11 of 38 industries below trend")).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/of 19 sectors/);
  });
  it("item 39: the standard width (no 760 px column) and two columns on a wide screen", () => {
    const css = src("styles/markets-today.css");
    expect(css).not.toMatch(/\.mkt \{[^}]*max-width: 760px/);
    expect(css).toMatch(/\.mkt-cols \{ display: grid; grid-template-columns: minmax\(0, 1fr\);/);   // a phone: one column held to the page (an auto column grew with the chart)
    expect(css).toMatch(/@media \(min-width: 1100px\) \{\s*\.mkt-cols \{ grid-template-columns: minmax\(0, 1\.35fr\) minmax\(0, 1fr\);/);
    draw();
    expect(document.querySelectorAll(".mkt-cols > .mkt-col")).toHaveLength(2);
  });
  it("item 20: the ticker tape is on every market page: the menu's Markets & economy pages and Markets today", () => {
    for (const p of ["/markets", "/sectors", "/sectors/rotation", "/premium/markets", "/fii-dii", "/macro", "/results", "/ipo", "/concalls", "/news", "/markets/seasonality"]) expect(showsTape(p), p).toBe(true);   // task #660 (27 Dec 2026, C9): these five had none
    expect(showsTape("/markets/anything")).toBe(false);
  });
});
