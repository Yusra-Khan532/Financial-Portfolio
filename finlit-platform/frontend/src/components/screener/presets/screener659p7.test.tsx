// @vitest-environment jsdom
// Task #659, phases 6 and 7 (the 17 Dec check of the Advanced stock screener, the 18 Dec recheck N1-N17 and the 3 points of 17 Dec). Each describe
// names its fault numbers; every test here fails on the page before this phase (fix/659-layout at 18390ee).
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
const ui = vi.hoisted(() => ({ gold: true }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => ui.gold, upgrade: vi.fn(), toast: vi.fn() }) }));
const authState = vi.hoisted(() => ({ ready: true }));
vi.mock("../../../lib/auth", async (o) => ({ ...(await o<object>()), useAuthMaybe: () => ({ ready: authState.ready }), useAuth: () => ({ ready: authState.ready, user: null }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "./PresetPage";
import { usePresetRoute, FIRST_LIST_DEFAULT } from "./usePresetRoute";
import { AdvancedScoreScreener } from "../../../pages/AdvancedScoreScreener";
import { SCREENER_PAGES } from "../../Layout";
import { CellValue, ScorePill, prismBadgeOf } from "./ScreenView";
import { LOADING_LIST } from "./LoadingRows";
import { MINUS } from "../../../lib/format";
import { resetScreenColsCache } from "../../../lib/screenCols";
import { p1, prismWord1, signed1, cname, unitOf, withUnit } from "../../../lib/screener659p7";
import type { PresetRow } from "../../../lib/presets";

const css = (f: string) => readFileSync(join(process.cwd(), "src/styles", f), "utf8");
const P = (id: string, name: string, group: string, extra: Record<string, unknown> = {}) => ({ id, name, group, cardText: name + " text", count: 12, asOf: "2026-12-16", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false, ...extra });
let LIST: Record<string, unknown> = {};
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const BASE = [col("rank", "#", "num0", "Company"), col("name", "Company", "text", "Company", "left"), col("price", "Close (₹)", "num2", "Price & size"), col("prism_final", "Prism", "score", "FinLit Prism"),
  col("prism_fundamental", "Growth & Profitability", "score", "FinLit Prism"), col("prism_valuation", "Valuation", "score", "FinLit Prism"), col("prism_quality", "Quality", "score", "FinLit Prism"),
  col("prism_risk", "Risk", "score", "FinLit Prism"), col("prism_st_score", "Short term", "score", "Technical views"), col("prism_lt_score", "Long term", "score", "Technical views"),
  col("added_on", "Added", "date", "On this list", "left"), col("since_added_pct", "Since added", "since", "On this list")];
const row = (i: number, o: Record<string, unknown> = {}): PresetRow => ({ symbol: `S${i}`, name: `Company ${i} Ltd`, rank: i + 1, price: 100 + i, ret_1d: 0.5, prism_final: 70.04, prism_fundamental: 70, prism_valuation: 60, prism_quality: 60, prism_risk: 60,
  prism_st_score: 30, prism_lt_score: 30, added_on: "2026-12-01", since_added_pct: 2, bench_since_added_pct: 0.4, market_cap: 50000, ...o } as PresetRow);
let calls: string[] = [];
let ROWS: PresetRow[] = [];
let EXTRA: Record<string, unknown> = {};
let COLS = BASE;
let menuGate: Promise<void> | null = null;
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); resetScreenColsCache(); calls = []; ui.gold = true; authState.ready = true; menuGate = null; EXTRA = {}; COLS = BASE;
  ROWS = Array.from({ length: 12 }, (_, i) => row(i));
  LIST = { asOf: "2026-12-16", tab: "advanced", groups: [{ id: "top-rated", name: "Top rated", featured: true, presets: [P("highest-rated-large", "Highest-rated large caps", "top-rated"), P("highest-rated-mid", "Highest-rated mid caps", "top-rated"), P("rating-upgrades", "Rating upgrades", "top-rated")] },
    { id: "trend", name: "Momentum", featured: true, presets: [P("momentum-leaders", "Momentum leaders", "trend")] }] };
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    calls.push(u);
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    const url = new URL(u, "http://x");
    if (/\/history/.test(u)) return ok({ sessions: [{ date: "2026-12-16", status: "latest", saved: true, count: 12 }, { date: "2026-12-15", saved: true, count: 11 }] });
    if (/\/left/.test(u)) return ok({ left: [{ symbol: "QUICKHEAL", added_on: null, left_on: "2026-12-16", sessions: null, change_pct: null, reason: null }], counts: { on: 1, upto: 1, after: 0 }, first: "2026-11-13" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    const m = /\/api\/screener\/presets\/([a-z-]+)$/.exec(url.pathname);
    if (m) return ok({ id: m[1], name: "Highest-rated large caps", asOf: "2026-12-16", count: ROWS.length, shown: ROWS.length, cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: ["Rule one"],
      columns: COLS, rows: ROWS, chips: [], pageSize: 25, offset: 0, available: ROWS.length, hasMore: false,
      list: { date: "2026-12-16", latest: "2026-12-16", count: ROWS.length, joined: 0, left: 1, prev: "2026-12-15", first: "2026-11-11", rulesUpdated: false },
      facets: { sizes: { Large: 6, Mid: 6 }, sectors: [], new: 0, ahead: 0 }, ...EXTRA });
    if (/\/api\/screener\/presets/.test(u)) { if (menuGate) await menuGate; return ok(LIST); }
    return ok({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
const Where = () => { const l = useLocation(); return <output data-testid="where">{l.search}</output>; };
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const Page = () => { const r = usePresetRoute(); return r.id ? <PresetPage route={r} /> : null; };
const mount = (qs: string) => render(<QueryClientProvider client={client()}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page /></MemoryRouter></QueryClientProvider>);
const mountPage = (qs = "") => render(<QueryClientProvider client={client()}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Routes><Route path="/advanced-score-screener" element={<AdvancedScoreScreener />} /></Routes><Where /></MemoryRouter></QueryClientProvider>);
const text = (n: ReactNode) => { const { container } = render(<>{n}</>); const t = (container.textContent ?? "").replace(/\s+/g, " ").trim(); cleanup(); return t; };

// ---------------------------------------------------------------------------------------------------------------------------- phase 6: loading
describe("fault 15: the menu and the list are asked for together; grey rows say 'Loading the list'; no unrelated reports", () => {
  it("the bare address asks for Top rated's first list before the menu of screens has answered", async () => {
    let open!: () => void;
    menuGate = new Promise<void>((r) => { open = r; });
    mountPage();
    await waitFor(() => expect(calls.some((u) => /\/api\/screener\/presets\/highest-rated-large\?/.test(u) || /\/api\/screener\/presets\/highest-rated-large$/.test(u.split("?")[0]))).toBe(true));
    expect(FIRST_LIST_DEFAULT).toBe("highest-rated-large");
    expect(calls.some((u) => /\/api\/screener\/(query|universe)/.test(u))).toBe(false);      // the whole-market table is not read for a ready-made list
    await act(async () => { open(); });
  });
  it("a ?preset= address asks for its list while the menu is still loading", async () => {
    let open!: () => void;
    menuGate = new Promise<void>((r) => { open = r; });
    mount("?preset=momentum-leaders");
    await waitFor(() => expect(calls.some((u) => u.split("?")[0].endsWith("/api/screener/presets/momentum-leaders"))).toBe(true));
    await act(async () => { open(); });
  });
  it("while the list loads, grey rows with 'Loading the list' replace the empty box", async () => {
    let open!: () => void;
    menuGate = new Promise<void>((r) => { open = r; });
    const slow = vi.fn(() => new Promise<Response>(() => undefined));
    const f = globalThis.fetch as unknown as (u: string) => Promise<Response>;
    vi.stubGlobal("fetch", vi.fn((u: string) => (u.split("?")[0].endsWith("/presets/momentum-leaders") ? slow() : f(u))));
    mount("?preset=momentum-leaders");
    expect(await screen.findByRole("status", { name: LOADING_LIST })).toBeTruthy();
    expect(document.querySelectorAll(".fl-lr").length).toBeGreaterThan(4);
    await act(async () => { open(); });
  });
  it("the screener pages warm no company reports (the eight unrelated reports)", () => {
    expect(SCREENER_PAGES.test("/advanced-score-screener")).toBe(true);
    expect(SCREENER_PAGES.test("/screener")).toBe(true);
    expect(SCREENER_PAGES.test("/dashboard")).toBe(false);
    expect(readFileSync(join(process.cwd(), "src/lib/mycompanies.ts"), "utf8")).toMatch(/export function useWarmMyCompanies\(on = true\)/);
  });
});

describe("fault 16: a loading state until the member's plan is known, never 'Unlock with Gold' before that", () => {
  it("before the account answers the page says it is checking the plan", () => {
    authState.ready = false; ui.gold = false;
    mountPage();
    expect(screen.getByRole("status", { name: "Checking your plan" })).toBeTruthy();
    expect(screen.queryByText(/Unlock with Gold/)).toBeNull();
  });
});
