// @vitest-environment jsdom
// Task #555 (advanced-screener v6, part A): one click on a group opens its first list (A1); the cards' "Open list" pill and the light-up (A2); a list's
// table with two heading rows, no dates and an (i) on each group (A3); "Prism Fundamental" built from its 4 pillars (A4); the group lines (A5); a trend as
// its label only (A6); no "in brief" strip, Include provisional in the toolbar (A7); the Columns panel of single columns with Prism change, Sector and
// Also on (A8). Each test here fails on the page before this task.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation, useNavigate } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "./PresetPage";
import { ScreensStrip } from "./ScreensStrip";
import { usePresetRoute } from "./usePresetRoute";
import { TrendChip, trendTitle } from "../TrendChip";
import { resetScreenColsCache } from "../../../lib/screenCols";
import type { PresetRow } from "../../../lib/presets";
import { FIG_TITLE } from "./FigurePicker";

const P = (id: string, name: string, group: string, o = {}) => ({ id, name, group, cardText: name + " text", count: 20, asOf: "2026-12-04", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false, ...o });
const PROV = { id: "include-provisional", label: "Include provisional", default: false, description: "Also lists companies whose rating is Provisional." };
const LIST = { asOf: "2026-12-04", tab: "advanced", groups: [
  { id: "top-rated", name: "Top rated", featured: true, presets: [P("empty-one", "Nothing tonight", "top-rated", { count: 0 }), P("hr", "Highest-rated large caps", "top-rated", { chips: [PROV] }), P("hm", "Highest-rated mid caps", "top-rated")] },
  { id: "sectors", name: "Sectors", presets: [P("sl", "Leaders in leading sectors", "sectors")] },
  { id: "safety", name: "Safety", presets: [P("higher-risk-list", "Higher-risk list", "safety"), P("rating-downgrades", "Rating downgrades", "safety")] },
] };
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const COLS = [col("rank", "#", "num0", "Company"), col("name", "Company", "text", "Company", "left"), col("price", "Price", "num2", "Price & size"), col("ret_1d", "Day", "pct", "Price & size"),
  col("market_cap", "Market cap (Rs Cr)", "cr", "Price & size"), col("prism_final", "Prism", "score", "FinLit Prism"), col("prism_fundamental", "Growth & Profitability", "score", "FinLit Prism"),
  col("prism_valuation", "Valuation", "score", "FinLit Prism"), col("prism_quality", "Quality", "score", "FinLit Prism"), col("prism_risk", "Risk", "score", "FinLit Prism"),
  col("prism_st_score", "Short term", "score", "Technical views"), col("prism_lt_score", "Long term", "score", "Technical views"),
  col("ret_3m", "3-month return", "pct", "Returns"), col("ret_6m", "6-month return", "pct", "Returns"), col("ret_1y", "1-year return", "pct", "Returns"), col("pct_from_high", "Down from 52-week high", "pct_down", "Returns"),
  col("sr_industry", "Industry", "text", "Sector reading", "left"), col("sr_rotation", "Rotation", "text", "Sector reading", "left"), col("sr_pulse", "Pulse", "text", "Sector reading", "left"),
  col("sr_peer", "Vs peers", "text", "Sector reading", "left"), col("sr_tailwinds", "Tailwinds", "num0", "Sector reading"),
  col("added_on", "Added", "date", "On this list", "left"), col("since_added_pct", "Since added", "since", "On this list"), col("rank_score", "Rank score", "num1", "This screen")];
const ROWS: PresetRow[] = [
  { symbol: "AAA", name: "Alpha Ltd", rank: 1, price: 100, ret_1d: 1, market_cap: 50000, prism_final: 81, prism_label: "Strong", prism_fundamental: 70, prism_valuation: 60, prism_quality: 80, prism_risk: 75,
    prism_st_score: 49.6, prism_lt_score: 50, ret_3m: 4, sr_industry: "Banks", sr_rank: 5, sr_ranked: 37, cls_sector: "Financial Services", cls_macro: "Financial Services", added_on: "2026-11-24", since_added_pct: 3.2, rank_score: 96,
    prism_before: 80, prism_before_rating: "Healthy", prism_before_day: "2026-11-04", prism_change: -6.4, prism_big: 1, also_on: ["hm", "rating-downgrades", "sl", "higher-risk-list", "gainers-day"] },
  { symbol: "BBB", name: "Beta Ltd", rank: 2, price: 50, ret_1d: -1, market_cap: 40000, prism_final: 72, prism_label: "Healthy", prism_fundamental: 50, prism_valuation: 40, prism_quality: 60, prism_risk: 55,
    prism_st_score: 49.4, prism_lt_score: null, ret_3m: -2, sr_industry: "Realty", cls_sector: "Realty", cls_macro: "Consumer Discretionary", added_on: "2026-12-01", since_added_pct: -1.5, rank_score: 90,
    prism_before: 71, prism_before_rating: "Healthy", prism_before_day: "2026-11-04", prism_change: 1.2, prism_big: 0, also_on: [] },
] as PresetRow[];
const DETAIL = (id: string, name: string) => ({ id, name, asOf: "2026-12-04", count: 2, shown: 2, cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: ["Rule one"],
  columns: COLS, rows: ROWS, chips: [], list: null, summary: { count: 2, held: 2, up: 1, down: 0, nearHigh: 1, highHeld: 2, sound: 2 } });

let calls: string[] = [];
beforeEach(() => {
  localStorage.clear(); resetScreenColsCache(); calls = [];
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    calls.push(u);
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    if (/\/history/.test(u)) return ok({ sessions: [] });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-13" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    const m = /\/api\/screener\/presets\/([a-z-]+)\?/.exec(u) ?? /\/api\/screener\/presets\/([a-z-]+)$/.exec(u);
    if (m && m[1] !== "list") return ok({ ...DETAIL(m[1], LIST.groups.flatMap((g) => g.presets).find((p) => p.id === m[1])?.name ?? m[1]), ...(m[1] === "sl" ? { ownSector: undefined } : {}) });
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({ rows: [] });
  }));
});
afterEach(cleanup);

const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.search}</output>; };
const Back = () => { const n = useNavigate(); return <button type="button" onClick={() => n(-1)}>Back</button>; };
/** The Advanced page in short: the strip over the main table, or a list's page (as AdvancedScoreScreener does). */
const Page = () => { const r = usePresetRoute(); return r.id ? <PresetPage route={r} /> : <><ScreensStrip route={r} /><p>All companies</p></>; };
const mount = (qs = "") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page /><Where /><Back /></MemoryRouter></QueryClientProvider>);
const loc = () => screen.getByTestId("loc").textContent;
const strip = () => screen.getByRole("region", { name: "Ready-made screens" });
const table = () => document.querySelector<HTMLTableElement>("table.psx3-t")!;
const headRow = () => [...table().tHead!.rows[1].cells];
const heads = () => headRow().map((c) => (c.querySelector("button")?.textContent ?? c.textContent!).replace(/[↕▲▼]/g, "").replace(/\s+/g, " ").trim());
const groupsOf = () => [...table().tHead!.rows[0].cells].map((c) => [c.querySelector(".psx3-gl")?.firstChild?.textContent ?? c.textContent, c.colSpan]);
const openList = async (qs = "?preset=hr") => { mount(qs); await screen.findByRole("table"); };
const tips = () => [...document.querySelectorAll(".fl-tip")].map((n) => n.textContent);
const panel = () => screen.getByRole("dialog", { name: "Columns" });
const tick = (name: string) => fireEvent.click(within(panel()).getByRole("checkbox", { name: new RegExp("^" + name) }));

describe("A1: one click on a group opens its first list", () => {
  it("first load: no group lit, no cards row, all companies, and the line says what a group click does", async () => {
    mount();
    await screen.findAllByRole("tab");
    expect(screen.getAllByRole("tab").filter((t) => t.getAttribute("aria-selected") === "true")).toHaveLength(0);
    expect(document.querySelector(".rms-cards")).toBeNull();
    expect(screen.getByText("All companies")).toBeTruthy();
    expect(strip().querySelector(".rms-hd p")!.textContent).toBe("Lists FinLit builds after every close. Pick a group and its first list opens below.");
  });
  it("a group click opens its first list that has companies (skipping None tonight), lights the cards and says so above them", async () => {
    mount();
    fireEvent.click(await screen.findByRole("tab", { name: /Top rated/ }));
    expect(loc()).toBe("?preset=hr");
    await screen.findByRole("table");
    expect(screen.getByRole("tab", { name: /Top rated/ }).getAttribute("aria-selected")).toBe("true");
    expect(strip().querySelector(".rms-hd p")!.textContent).toBe("Lists FinLit builds after every close.");
    // task #659 (A3): the hint line is the one-line GroupLine (p1-hint)
    expect(strip().querySelector(".p1-hint")!.textContent).toBe("Top rated has 3 lists · showing Highest-rated large caps.");   // task #659 (faults 27, N17): it names the open list
    expect(strip().querySelector(".rms-cards")!.className).toContain("fl-lit");
    const on = strip().querySelector(".rms-card.is-on")!;
    expect(on.textContent).toContain("Highest-rated large caps");
    expect(on.querySelector(".fl-cta-s")!.textContent).toBe("Showing");
  });
  it("a group with one list says so", async () => {
    mount();
    fireEvent.click(await screen.findByRole("tab", { name: /Sectors/ }));
    await screen.findByRole("table");
    expect(strip().querySelector(".p1-hint")!.textContent).toBe("Sectors has 1 list · showing Leaders in leading sectors.");   // task #659 (faults 27, N17)
  });
  it("a card click opens that list and ends the light-up; Clear screen and Back both return to the first load", async () => {
    mount();
    fireEvent.click(await screen.findByRole("tab", { name: /Top rated/ }));
    await screen.findByRole("table");
    fireEvent.click(within(strip()).getByText("Highest-rated mid caps").closest("button")!);
    expect(loc()).toBe("?preset=hm");
    expect(strip().querySelector(".rms-cards")!.className).not.toContain("fl-lit");
    expect(strip().querySelector(".p1-hint")!.textContent).toContain("Top rated has 3 lists");   // task #659 (A3): the hint stays above the cards
    fireEvent.click(screen.getByRole("button", { name: "Clear screen" }));   // task #659 (P1)
    expect(loc()).toBe("?all=1");      // task #659 (A1): the bare address opens Top rated's first list, so Clear names the all-companies page
    await screen.findByText("All companies");
    expect(document.querySelector(".rms-cards")).toBeNull();
    expect(screen.getAllByRole("tab").filter((t) => t.getAttribute("aria-selected") === "true")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(loc()).toBe("?preset=hm");
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(loc()).toBe("");
    expect(document.querySelector(".rms-cards")).toBeNull();
  });
  it("a ?preset= link lights its group and card with no light-up", async () => {
    await openList("?preset=hm");
    expect(screen.getByRole("tab", { name: /Top rated/ }).getAttribute("aria-selected")).toBe("true");
    expect(strip().querySelector(".rms-card.is-on")!.textContent).toContain("Highest-rated mid caps");
    expect(strip().querySelector(".rms-cards")!.className).not.toContain("fl-lit");
    expect(strip().querySelector(".p1-hint")!.textContent).toContain("Top rated has 3 lists");
  });
});

describe("B1.2: the broad market line over the Sectors and Momentum cards", () => {
  it("a dot and the line from the server's reading, with its second line; weak in amber, strong in green; not over other groups", async () => {
    const market = { median63: -4.94, line: 5, strong: false, asOf: "2026-12-04" };
    const lists = { ...LIST, market, groups: [...LIST.groups, { id: "trend", name: "Momentum", presets: [P("up", "Momentum leaders", "trend")] }] };
    vi.mocked(fetch).mockImplementation(async (u) => ({ ok: true, status: 200, headers: new Headers(), json: async () => (/\/presets\/(?:[a-z-]+\?|(?:up|sl|hr)$)/.test(String(u)) ? DETAIL("sl", "x") : lists) }) as unknown as Response);
    mount("?preset=sl");
    // task #659 (A3): "· ● Broad market: [state] · the typical NSE stock [±x%] over 3 months" + i, on the hint's row; no cut-off on the page
    const note = await screen.findByText(/^Broad market:/);
    expect(note.textContent).toBe("Broad market: weak · the typical NSE stock −4.9% over 3 months");
    const p = note.closest(".p1m-mkt")!;
    expect(p.querySelector(".p1-dot")!.className).toBe("p1-dot p1m-dn");
    expect(document.body.textContent).not.toMatch(/reads strong above/);
    fireEvent.click(screen.getByRole("tab", { name: /Momentum/ }));
    expect(strip().querySelector(".p1m-mkt")).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: /Top rated/ }));
    expect(strip().querySelector(".p1m-mkt")).toBeNull();
    cleanup();
    vi.mocked(fetch).mockImplementation(async (u) => ({ ok: true, status: 200, headers: new Headers(), json: async () => (/\/presets\/(?:[a-z-]+\?|(?:up|sl|hr)$)/.test(String(u)) ? DETAIL("sl", "x") : { ...lists, market: { ...market, median63: 6.2, strong: true } }) }) as unknown as Response);
    mount("?preset=sl");
    expect((await screen.findByText(/^Broad market:/)).textContent).toBe("Broad market: strong · the typical NSE stock +6.2% over 3 months");
    expect(document.querySelector(".p1m-mkt .p1-dot")!.className).toBe("p1-dot p1m-up");
  });
});

describe("A3-A5: the list's table header", () => {
  it("two rows; the groups without dates, each but Company and Returns with an (i); Since added has none", async () => {
    await openList();
    expect(table().tHead!.rows).toHaveLength(2);
    expect(table().querySelector("tr.psx3-k")).toBeNull();
    expect(groupsOf()).toEqual([["Company", 2], ["Price", 1], ["FinLit Prism", 3], ["On this list", 1]]);   // task #659 (C14): the 4 pillars fold away
    for (const g of ["Price", "FinLit Prism", "On this list"]) expect(within(table().tHead!.rows[0]).getByRole("button", { name: `About ${g}` })).toBeTruthy();
    expect(headRow().find((c) => /Since added/.test(c.textContent!))!.querySelector("button[aria-label^='About']")).toBeNull();
    expect(table().textContent).not.toMatch(/· \d{1,2} (Nov|Dec)/);
  });
  it("the (i) note: one at a time, under the (i); closes on the (i) again, Esc (focus back) and a click elsewhere", async () => {
    await openList();
    const prism = within(table().tHead!.rows[0]).getByRole("button", { name: "About FinLit Prism" });
    fireEvent.click(prism);
    expect(tips()).toEqual(["FinLit Prism reads a company two ways. Prism Fundamental rates its financial health from its filings, 0 to 100 (Strong, Healthy, Average, Weak, Poor). It is built from the 4 pillars beside it: Growth, Valuation, Quality and Safety index; a higher Safety index means lower risk. Short term and Long term show which way the price has been moving."]);
    fireEvent.click(within(table().tHead!.rows[0]).getByRole("button", { name: "About Price" }));
    expect(tips()).toEqual(["The last close, and that day's change."]);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(tips()).toEqual([]);
    expect(document.activeElement!.getAttribute("aria-label")).toBe("About Price");
    fireEvent.click(prism); fireEvent.click(prism);
    expect(tips()).toEqual([]);
    fireEvent.click(prism); fireEvent.mouseDown(document.body);
    expect(tips()).toEqual([]);
  });
  it("Close (₹); Prism Fundamental with 'from the 4 pillars →' over the gold-bracketed pillars; the group lines", async () => {
    await openList();
    expect(heads().slice(2, 4)).toEqual(["Close (₹)", "Prism Fundamental"]);
    const pf = headRow().find((c) => c.classList.contains("fl-pf"))!;
    expect(within(pf).getByRole("button", { name: "Sort by Prism Fundamental" })).toBeTruthy();
    // task #659 (fault 21): no fold link in the header; the pillars stay folded on this list until Columns opens them
    expect(within(pf).queryByRole("button", { name: /^from the 4 pillars/ })).toBeNull();
    expect(headRow().filter((c) => c.classList.contains("fl-pil"))).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ })); tick("4 fundamental pillars");
    // task #660 (09-i1): each pillar head also has an i now, so its name is read from its sort button
    expect(headRow().filter((c) => c.classList.contains("fl-pil")).map((c) => [c.querySelector("button")!.textContent!.replace(/[↕\s]+$/, ""), c.classList.contains("fl-pil-a"), c.classList.contains("fl-pil-z")]))
      .toEqual([["Growth", true, false], ["Valuation", false, false], ["Quality", false, false], ["Risk", false, true]]);
    expect(headRow().filter((c) => c.classList.contains("fl-gs")).map((c) => heads()[headRow().indexOf(c)])).toEqual(["Close (₹)", "Prism Fundamental", "Since added"]);
    expect(headRow().filter((c) => c.classList.contains("fl-ss")).map((c) => heads()[headRow().indexOf(c)])).toEqual(["Short term"]);
    const row = table().tBodies[0].rows[0];
    expect([...row.cells].filter((c) => c.classList.contains("fl-gs")).length).toBe(3);
    expect(table().className).toContain("fl-two");
  });
});

describe("A6: a trend shows its label only", () => {
  it("the five bands and Not read yet, from the unrounded reading; the reading in the tooltip", () => {
    const { container } = render(<>{[50, 49.6, 49.4, 20, 19.9, -20, -20.1, -50, -50.1, null].map((v, i) => <TrendChip key={i} v={v} />)}</>);
    expect([...container.querySelectorAll(".fl-tl")].map((c) => [c.className, c.textContent])).toEqual([
      ["fl-tl hi is-strong", "▲ Strong uptrend"], ["fl-tl hi", "▲ Uptrend"], ["fl-tl hi", "▲ Uptrend"], ["fl-tl hi", "▲ Uptrend"], ["fl-tl flat", "► Sideways"],
      ["fl-tl lo", "▼ Downtrend"], ["fl-tl lo", "▼ Downtrend"], ["fl-tl lo is-strong", "▼ Strong downtrend"], ["fl-tl lo is-strong", "▼ Strong downtrend"], ["fl-tl", "· Not read yet"]]);
    expect(trendTitle("Short term", 41)).toBe("Short term: Uptrend (reading +41 on a scale of −100 to +100)");
  });
  it("in the table: the label, the tooltip; Columns › Trend readings adds the number; sorting uses the reading", async () => {
    await openList();
    const st = () => [...table().tBodies[0].rows].map((r) => r.cells[headRow().findIndex((c) => /Short term/.test(c.textContent!))]);
    expect(st().map((c) => c.textContent)).toEqual(["▲ Uptrend", "▲ Uptrend"]);
    expect(st()[0].getAttribute("title")).toBe("Short term: Uptrend (reading +50 on a scale of −100 to +100)");
    const lt = [...table().tBodies[0].rows].map((r) => r.cells[headRow().findIndex((c) => /Long term/.test(c.textContent!))].textContent);
    expect(lt).toEqual(["▲ Strong uptrend", "· Not read yet"]);
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    tick("Trend readings");
    expect(st().map((c) => c.textContent)).toEqual(["▲ Uptrend+50", "▲ Uptrend+49"]);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Short term" }));
    expect([...table().tBodies[0].rows].map((r) => r.cells[1].textContent)).toEqual([expect.stringContaining("AAA"), expect.stringContaining("BBB")]);
  });
});

describe("A7: no 'in brief' strip; Include provisional in the toolbar", () => {
  it("no .psx3-sum and no 'Options' label; the option and its (i) before Expand table, and it still works", async () => {
    await openList();
    expect(document.querySelector(".psx3-sum")).toBeNull();
    expect(document.body.textContent).not.toMatch(/in a long-term uptrend|Options/);
    const bar = document.querySelector(".psx3-tools .psx3-tr")!;
    expect([...bar.children].map((c) => c.textContent!.trim())).toEqual(["Include provisionali", "Expand", "Columns ▾"]);   // task #659 (B7): "Expand"
    fireEvent.click(within(bar as HTMLElement).getByRole("button", { name: "Include provisional" }));
    expect(loc()).toContain("include-provisional");
  });
});

describe("A8: Columns, one column at a time", () => {
  it("the panel: what the table shows, then a check box per column by its group; the footer; Rank score and the trend readings off at first", async () => {
    await openList();
    expect(heads()).not.toContain("Rank score");
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    const secs = [...panel().querySelectorAll(".fl-cp-sec")].map((s) => [s.querySelector(".fl-cp-k")!.textContent, [...s.querySelectorAll("label")].map((l) => [l.querySelector("b")!.textContent, l.querySelector("input")!.checked])]);
    expect(secs).toEqual([
      ["In this table", [["Rank score", false], ["Trend readings", false], ["4 fundamental pillars", false], ["Short and long-term trend", true]]],
      ["FinLit Prism", [["Prism change", false]]],
      ["Sector reading", [["Sector", false], ["Industry", false], ["Rotation", false], ["Pulse", false], ["Vs peers", false], ["Tailwinds", false]]],
      ["On this list", [["Also on", false]]],
      ["Price and returns", [["Market cap", false], ["3-month return", false], ["6-month return", false], ["1-year return", false], ["Down from 52-week high", false], ["3-month chart", false]]],
      [FIG_TITLE, []]]);   // task #660 (09-s11): then Any figure, a search with no figure ticked yet
    expect(panel().querySelector("label")!.querySelector("small")!.textContent).toBe("The list is already in this order");
    expect(panel().querySelector(".fl-cp-foot")!.firstChild!.textContent).toBe("Your choice stays with this screen, and for your next visit.");   // task #659 (C18)
    expect(document.body.textContent).not.toMatch(/\+4 columns|\+5 columns|Returns and 52-week high/);
  });
  it("each tick shows its column at once, in its group; the choice stays with this screen and after a reload (task #659, C18)", async () => {
    await openList();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    tick("Industry");
    expect(heads()).toContain("Industry"); expect(heads()).not.toContain("Rotation");
    tick("Market cap"); tick("Prism change"); tick("Sector"); tick("Also on"); tick("Rank score"); tick("3-month return");
    expect(within(panel()).getByText("6 added")).toBeTruthy();   // Rank score is the table's own column, not an added one
    expect(heads().slice(2)).toEqual(["Close (₹)", "Mkt cap (₹ Cr)", "Prism Fundamental", "Short term", "Long term", "Prism change",
      "3 months", "Sector", "Industry", "Since added", "Also on", "Rank score"]);
    expect(groupsOf()).toEqual([["Company", 2], ["Price", 2], ["FinLit Prism", 4], ["Returns", 1], ["Sector reading", 2], ["On this list", 2], ["This screen", 1]]);
    expect(JSON.parse(localStorage.getItem("fl.screenCols.v2")!).byScreen.hr.on).toEqual(["ind", "mcap", "pchg", "sec", "also", "r3"]);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeNull();
    expect(document.activeElement!.textContent).toMatch(/^Columns/);
    cleanup(); resetScreenColsCache();
    await openList("?preset=hm");
    expect(heads()).not.toContain("Industry");          // another screen keeps its own columns
    cleanup(); resetScreenColsCache();
    await openList("?preset=hr");
    expect(heads()).toEqual(expect.arrayContaining(["Industry", "Prism change", "Sector", "Also on", "Rank score", "Mkt cap (₹ Cr)"]));
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.click(within(panel()).getByRole("button", { name: "Reset to this screen’s columns" }));
    expect(heads()).not.toContain("Industry");
    expect((within(panel()).getByRole("button", { name: "Reset to this screen’s columns" }) as HTMLButtonElement).disabled).toBe(true);
    expect(within(panel()).getByText("These are this screen’s own columns.")).toBeTruthy();
  });
  it("closes on × and on a click outside", async () => {
    await openList();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.click(within(panel()).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeNull();
  });
  it("the three new cells: Prism change, Sector and Also on (warning lists first in red; Top gainers and the list itself not counted)", async () => {
    await openList();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    tick("Prism change"); tick("Sector"); tick("Also on");
    const cell = (sym: string, h: string) => [...table().tBodies[0].rows].find((r) => r.textContent!.includes(sym))!.cells[heads().indexOf(h)];
    expect(cell("AAA", "Prism change").querySelector(".psx3-ret")!.className).toBe("psx3-ret dn");
    expect(cell("AAA", "Prism change").textContent).toBe("−6.4from 80.0 Strong");   // task #659 (fault 11): the word of the shown score (79.96 reads 80.0 Strong)
    expect(cell("BBB", "Prism change").querySelector("[aria-label='No big change']")!.textContent).toBe("−");   // task #659 (fault 41): a dash, the words in its label
    expect(cell("BBB", "Prism change").querySelector(".fl-steady")).toBeTruthy();
    expect(cell("AAA", "Sector").textContent).toBe("Financial Services");
    expect(cell("BBB", "Sector").textContent).toBe("RealtyConsumer Discretionary");
    const also = cell("AAA", "Also on");
    expect(also.querySelector("b")!.textContent).toBe("4 lists");
    expect(also.querySelector(".fl-warn")!.textContent).toBe("⚠ Rating downgrades · Higher-risk list");
    expect(also.querySelectorAll("small")[1].textContent).toBe("Highest-rated mid caps · Leaders in leading sectors");
    expect(also.getAttribute("title")).toBe("Also on: Rating downgrades · Higher-risk list · Highest-rated mid caps · Leaders in leading sectors");
    expect(cell("BBB", "Also on").textContent).toBe("Only this list");
    for (const h of ["Prism change", "Sector", "Also on"]) expect(within(headRow()[heads().indexOf(h)]).getByRole("button", { name: `About ${h}` })).toBeTruthy();
    // Also on sorts by how many lists
    fireEvent.click(screen.getByRole("button", { name: "Sort by Also on" }));
    expect(table().tBodies[0].rows[0].textContent).toContain("AAA");
  });
  it("a Sectors list: the five sector columns are its own, ticked and greyed; Sector goes first in their group", async () => {
    await openList("?preset=sl");
    expect(heads()).toEqual(expect.arrayContaining(["Industry", "Rotation", "Pulse", "Vs peers", "Tailwinds"]));
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    const own = [...panel().querySelectorAll("label.is-has")].map((l) => [l.querySelector("b")!.textContent, l.querySelector("small")!.textContent, l.querySelector("input")!.checked, l.querySelector("input")!.disabled]);
    expect(own).toEqual(["Industry", "Rotation", "Pulse", "Vs peers", "Tailwinds"].map((n) => [n, "This list’s own column", true, true]));
    tick("Sector");
    const i = heads().indexOf("Sector");
    expect(heads().slice(i, i + 6)).toEqual(["Sector", "Industry", "Rotation", "Pulse", "Vs peers", "Tailwinds"]);
  });
  it("ticking the 4 pillars in Columns opens them; unticking folds them again (task #659, C14; fault 21: Columns is the one place)", async () => {
    await openList();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    tick("4 fundamental pillars");
    expect(heads()).toEqual(expect.arrayContaining(["Growth", "Valuation", "Quality", "Risk"]));
    expect(document.querySelector(".fl-fold")).toBeNull();
    tick("4 fundamental pillars");
    expect(heads()).not.toContain("Growth");
    await act(async () => undefined);
  });
});
