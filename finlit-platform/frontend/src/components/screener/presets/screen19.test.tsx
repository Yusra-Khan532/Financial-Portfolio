// @vitest-environment jsdom
// Task #504 (developer file 45, pack of 4 Dec) S19: the screen's table fits its box. Market cap and the 3-month chart start off (both stay in Columns), the
// Report column goes (the row opens the report), the Prism rating and an all-"Rated" status sit under the score, the Added day sits inside Since added, the
// tick box shares the # column with the rank, the company line says the size first, and the long Fundamental heading is shortened with its full name kept.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("lightweight-charts", () => ({ createChart: () => ({ addSeries: () => ({ setData: () => undefined, createPriceLine: () => undefined }), timeScale: () => ({ fitContent: () => undefined }), remove: () => undefined, applyOptions: () => undefined }),
  CandlestickSeries: {}, LineSeries: {}, ColorType: { Solid: "solid" }, LineStyle: { Dashed: 2 } }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "./PresetPage";
import { usePresetRoute } from "./usePresetRoute";
import { listColumns, scoreWord, tableColumns } from "./ScreenView";
import { COLS_START } from "../../../lib/screenCols";
import { saveScreenView, type HistorySession, type PresetColumn } from "../../../lib/presets";

const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const SESSIONS = [{ date: "2026-12-02", count: 3, rulesUpdated: false, status: "latest", saved: true }] as HistorySession[];
const LIST = { asOf: "2026-12-02", groups: [{ id: "top-rated", name: "Top rated", presets: [{ id: "hr", name: "Highest-rated large caps", group: "Top rated", cardText: "c", count: 3, asOf: "2026-12-02", status: "live", blockedReason: null, chips: [], howItWorks: [], locked: false }] }] };
const COLS = [col("price", "LTP", "num2", "Price"), col("market_cap", "Market cap", "cr", "Price"), col("added_on", "Added", "date", "On this list", "left"), col("since_added_pct", "Since added", "since", "On this list"),
  col("prism_final", "Prism score", "score", "FinLit Prism"), col("prism_label", "Prism rating", "text", "FinLit Prism", "left"), col("prism_status", "Rating status", "text", "FinLit Prism", "left"),
  col("prism_fundamental", "Fundamental growth score", "score", "FinLit Prism")];
const ROWS = [
  { symbol: "AAA", name: "Alpha Ltd", rank: 1, top: true, price: 120, market_cap: 250000, added_on: "2026-11-11", added_baseline: true, since_added_pct: 4.2, bench_since_added_pct: 1.1, price_added: 115, price_on: 120, prism_final: 82, prism_label: "Strong", prism_status: "Rated", prism_fundamental: 70, sector: "Banks", badges: [] },
  { symbol: "BBB", name: "Beta Ltd", rank: 2, top: true, price: 80, market_cap: 120000, added_on: "2026-11-20", since_added_pct: -1.5, price_added: 81, price_on: 80, prism_final: 55, prism_label: "Average", prism_status: "PROVISIONAL", prism_fundamental: 50, sector: "IT", badges: [] },
];
const HR = { id: "hr", name: "Highest-rated large caps", asOf: "2026-12-02", count: 2, shown: 2, topCount: 2, listText: "Top 2", cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: [], chips: [],
  columns: COLS, rows: ROWS, list: { date: "2026-12-02", latest: "2026-12-02", count: 2, joined: 0, left: 0, prev: null, first: "2026-11-11", rulesUpdated: false } };

beforeEach(() => {
  localStorage.clear(); saveScreenView("table");
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    if (/\/history/.test(u)) return ok({ sessions: SESSIONS });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-11" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    if (/\/presets\/hr/.test(u)) return ok(HR);
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({ rows: [] });
  }));
});
afterEach(cleanup);
const Page = () => { const r = usePresetRoute(); return <PresetPage route={r} basics={<span>basics</span>} />; };
const mount = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener?preset=hr"]}><Page /></MemoryRouter></QueryClientProvider>);
const heads = (t: HTMLElement) => [...t.querySelectorAll("thead tr.psx3-c th button[aria-label^='Sort by']")].map((b) => b.textContent!.replace(/[▲▼↕]/g, "").replace(/\s+/g, " ").trim());

describe("S19 the columns", () => {
  it("Market cap and the 3-month chart start off; both stay in Columns", () => {
    // task #555 (A8): one column at a time; nothing is added at first
    expect(COLS_START.on).toEqual([]);
    expect(listColumns(COLS as PresetColumn[], COLS_START, { past: false }).map((c) => c.key)).not.toContain("market_cap");
    expect(listColumns(COLS as PresetColumn[], { ...COLS_START, on: ["mcap"] }, { past: false }).map((c) => c.key)).toContain("market_cap");
  });
  it("the table drops the columns that repeat the row: Added (inside Since added), Prism rating and Rating status (under the score)", () => {
    const keys = tableColumns(COLS as PresetColumn[]).map((c) => c.key);
    expect(keys).not.toContain("added_on"); expect(keys).not.toContain("prism_label"); expect(keys).not.toContain("prism_status");
    expect(keys).toEqual(expect.arrayContaining(["since_added_pct", "prism_final", "prism_fundamental"]));
    // without the score, the rating keeps its own column; without Since added, Added keeps its own
    expect(tableColumns(COLS.filter((c) => c.key !== "prism_final") as PresetColumn[]).map((c) => c.key)).toContain("prism_label");
    expect(tableColumns(COLS.filter((c) => c.key !== "since_added_pct") as PresetColumn[]).map((c) => c.key)).toContain("added_on");
  });
  it("the word under the score: the rating, the status only when it is not Rated", () => {
    expect(scoreWord({ symbol: "A", prism_label: "Strong", prism_status: "Rated" } as never)).toBe("Strong");
    expect(scoreWord({ symbol: "A", prism_label: "Average", prism_status: "PROVISIONAL" } as never)).toBe("Average · Provisional");
    expect(scoreWord({ symbol: "A", prism_status: "not_rated" } as never)).toBe("Not rated");
    expect(scoreWord({ symbol: "A" } as never)).toBeNull();
  });
});

describe("S19 on an open screen", () => {
  it("no Report, 3 months, Market cap, Added, Prism rating or Rating status heading; Growth keeps its full name", async () => {
    mount();
    const table = await screen.findByRole("table");
    expect(table.classList.contains("psx3-one")).toBe(true);
    const h = heads(table);
    for (const gone of ["Report", "Market cap", "Added", "Prism rating", "Rating status"]) expect(h).not.toContain(gone);
    expect([...table.querySelectorAll("thead th")].some((th) => /^(3 months|Report|Chart and report)/.test(th.textContent!.trim()))).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: /^from the 4 pillars/ }));     // task #659 (C14): the pillars fold away until opened
    expect(heads(table)).toContain("Growth");
    const g = screen.getByRole("button", { name: "Sort by Fundamental growth score" });
    expect(g.getAttribute("title")).toBe("Fundamental growth score");
    expect([...table.querySelectorAll("thead tr.psx3-g th")].some((th) => th.textContent!.startsWith("On this list"))).toBe(true);
  });
  it("the rows: rank and tick box in one cell, size first in the company line, 'since 11 Nov' inside Since added, the word under the score", async () => {
    mount();
    const table = await screen.findByRole("table");
    const tr = table.querySelectorAll("tbody tr");
    const first = tr[0].querySelector("td.psx-n")!;
    const box = first.querySelector("input.psx-pick") as HTMLInputElement;
    expect(box.getAttribute("aria-label")).toBe("Select AAA");
    expect(box.tabIndex).not.toBe(-1);
    expect(table.querySelector("thead th.psx-n input.psx-pick")).toBeTruthy();
    expect(tr[0].querySelector(".psx-sel, td.psx-rep")).toBeNull();
    const line = tr[0].querySelector("td.psx-co small, .psx3-co small")?.textContent ?? "";
    expect(line).toMatch(/^Large cap/);
    expect(tr[0].querySelector(".psx3-since")!.textContent).toBe("since 11 Nov");
    // task #542 item 54: the score is the one badge, its word inside it (provisional after the word)
    expect(tr[0].querySelector(".sbx .sbx-w")!.textContent).toBe("Strong");
    expect(tr[1].querySelector(".sbx .sbx-w")!.textContent).toBe("Average");
    expect(tr[1].querySelector(".sbx .sbx-st")!.textContent).toBe("provisional");
    const sinceTd = tr[0].querySelector(".psx3-since")!.closest("td")!;
    expect(sinceTd.getAttribute("title") ?? sinceTd.querySelector("[title]")?.getAttribute("title")).toMatch(/On the list since the first saved list, 11 Nov/);
    fireEvent.click(box);
    expect(box.checked).toBe(true);
  });
  it("Columns turns Market cap and the 3-month chart back on", async () => {
    mount();
    const table = await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.click(screen.getByRole("checkbox", { name: /Market cap/ }));
    expect(heads(table).some((t) => /Market cap/.test(t))).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: /3-month chart/ }));
    expect([...table.querySelectorAll("thead tr.psx3-c th")].some((th) => /3 months/.test(th.textContent!))).toBe(true);
  });
});

describe("S19 styles", () => {
  it("the # column holds rank and box; the box shows on hover, focus or once ticked; scoped to the screen's table", () => {
    const css = readFileSync(join(__dirname, "../../../styles/psx45.css"), "utf8");
    expect(css).toMatch(/table\.psx3-t\.psx3-one\s*\{[^}]*--psx-w-sel:\s*0px/);
    expect(css).toMatch(/\.psx-pick/);
    expect(css).toMatch(/:focus-within/);
    expect(css).toMatch(/\.psx3-since/);
    expect(css).toMatch(/\.psx3-w/);
  });
  it("in the slim table a long heading wraps at 112 px (176 px elsewhere, as before)", () => {
    const css = readFileSync(join(__dirname, "../../../styles/psx45.css"), "utf8");
    expect(css).toMatch(/table\.psx3-t\.psx3-one thead tr\.psx3-c th button\.psx3-hw \{ width: 112px; \}/);
    expect(css).toMatch(/table\.psx3-t thead tr\.psx3-c th button\.psx3-hw \{ width: 176px;/);
    // task #659 (C11): which heading wraps is now set by its words (over 12 characters), not its drawn width
    const js = readFileSync(join(__dirname, "screenTable.ts"), "utf8");
    expect(js).toMatch(/headingWraps\(b\.textContent/);
  });
  it("Top gainers and the theme view (no Columns menu) drop Market cap too: the company line says the size", () => {
    const src = readFileSync(join(__dirname, "ScreenView.tsx"), "utf8");
    expect(src).toMatch(/allCols\.filter\(\(c\) => !HIDDEN\.has\(c\.key\) && c\.key !== "market_cap"\)/);
  });
});
