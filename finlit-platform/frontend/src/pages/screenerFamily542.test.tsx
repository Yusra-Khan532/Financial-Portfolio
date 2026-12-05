// @vitest-environment jsdom
// Task #542, item 18 (M18, 5 Dec 2026): "Screener family header. Stock screener, Advanced stock screener and Query builder: the same three-pill switcher and
// the same date line ("Prism scores 5 Dec 2026 · prices of the 4 Dec close"). Query builder shows both hero buttons and a "FIND STOCKS" sub-nav: keep only
// the pills." Before: the Query builder had the shared page header with "Stock Screener →" and "Advanced Screener →" and a "Find stocks" tab strip under it;
// the Advanced page for a plan below Gold had a page header with two buttons and no pills; each page said its date in its own words or not at all.
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const RATIOS = { ratios: [], aliases: 0, examples: [], limits: { chars: 2000, export: false }, recentResults: { available: false } };
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: { id: "u1" }, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/query", async (orig) => ({
  ...(await orig<typeof import("../lib/query")>()),
  useRatios: () => ({ data: RATIOS, isLoading: false, isError: false, refetch: vi.fn() }),
  useBaskets: () => ({ data: { baskets: [], max: 100, plan: "basic" }, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasket: () => ({ data: undefined }),
  useBasketActions: () => ({ create: { mutate: vi.fn(), isPending: false }, update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
  validateQuery: vi.fn(() => new Promise(() => {})),
}));
import { UIProvider } from "../lib/ui";
import { QueryBuilder } from "./QueryBuilder";
import { AdvancedUpgrade } from "../components/screener/AdvancedUpgrade";

const LINE = "Prism scores 5 Dec 2026 · prices of the 4 Dec close";
const draw = (path: string, node: React.ReactNode) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><UIProvider>{node}</UIProvider></MemoryRouter></QueryClientProvider>);
const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("fetch", vi.fn(async (url: string) => String(url).includes("/api/screener/dates")
    ? new Response(JSON.stringify({ prismAsOf: "2026-12-05", pricesAt: "2026-12-04T10:31:38+00:00" }), { status: 200, headers: { "content-type": "application/json" } })
    : new Response("{}", { status: 200, headers: { "content-type": "application/json" } })));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function family(current: string) {
  const head = screen.getByRole("banner");
  const pills = within(screen.getByRole("navigation", { name: "Screeners" })).getAllByRole("link");
  expect(pills.map((a) => a.textContent)).toEqual(["Stock screener", "Advanced stock screener", "Query builder"]);
  expect(pills.map((a) => a.getAttribute("aria-current"))).toEqual(pills.map((a) => (a.textContent === current ? "page" : null)));
  return head;
}

describe("task #542 item 18: one screener family header", () => {
  it("Query builder: the three pills and the date line; no hero buttons and no 'Find stocks' strip", async () => {
    draw("/query-builder", <QueryBuilder />);
    const head = family("Query builder");
    await waitFor(() => expect(head.querySelector(".xsh-date")?.textContent).toBe(LINE));
    expect(screen.queryByRole("navigation", { name: "Find stocks" })).toBeNull();
    expect(document.querySelector(".ph, .ph-lk, nav.fst")).toBeNull();
    expect(screen.queryByRole("link", { name: /Stock Screener →|Advanced Screener →/ })).toBeNull();
  });
  it("Advanced stock screener below Gold: the same pills and date line in place of the two-button page header", async () => {
    draw("/advanced-score-screener", <AdvancedUpgrade />);
    const head = family("Advanced stock screener");
    await waitFor(() => expect(head.querySelector(".xsh-date")?.textContent).toBe(LINE));
    expect(document.querySelector(".ph")).toBeNull();
  });
  it("all three pages (and the open ready-made screen) build the line from the one hook; the old tab strip is gone", () => {
    for (const f of ["pages/ScreenerPro.tsx", "pages/QueryBuilder.tsx", "components/screener/AdvancedUpgrade.tsx", "components/screener/presets/PresetPage.tsx"]) expect(src(f), f).toMatch(/useScreenerDateLine\(\)/);
    expect(src("pages/AdvancedScoreScreener.tsx")).toMatch(/headerDateLine\(screenerDateLine\(dates\.data\?\.prismAsOf, dates\.data\?\.pricesAt\)/);
    expect(src("pages/QueryBuilder.tsx")).not.toMatch(/FindStocksTabs|links=\{\["\/screener", "\/advanced-score-screener"\]\}/);
    expect(src("styles/presets.css")).not.toMatch(/\.fst\b/);
  });
});
