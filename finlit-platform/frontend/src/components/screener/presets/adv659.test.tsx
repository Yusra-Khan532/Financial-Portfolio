// @vitest-environment jsdom
// Task #659 (advanced-screener-update pack, PAGE-CHANGES A-F and SPEC-all-rounders 4): the page side of the update. Each test here fails on the page
// before this task. The no-sideways-scroll check at 1440 px is measured in a real browser (Playwright), not here.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { useRef, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "./PresetPage";
import { ScreensStrip, cardCols } from "./ScreensStrip";
import { useOpenFirstList, usePresetRoute } from "./usePresetRoute";
import { ColumnsButton } from "./ColumnsPanel";
import { PsxInfo } from "./PsxInfo";
import { CHECKED_AGAIN, SAVE_OFF, noMatch, screenDefaults } from "./ScreenView";
import { AR_FOOTER, AR_LIST_INFO, KEY_HEADER, arSummary, VerdictBadge, arFund, fromHighText, keySpec, onText, setupsText, shortLabel, verdictCell, wraps } from "./listKey";
import { FIT_TIGHT, attachScreenTable, headingWraps } from "./screenTable";
import { NOTE_UP, placeNote } from "../../../lib/notePlace";
import { P1Info } from "../../../p1/track/Info";
import { RANGE_ERROR, rangeOk } from "./AdvScreenFilters";
import { useOutside } from "../../../lib/outside";
import { NO_BAR, barFromParams, liftMeta, presetParams, sortFromParams, sortPresetRows, stateParams, pageFromParams, type PresetColumn, type PresetRow } from "../../../lib/presets";
import { PILLARS_OPEN_BY_DEFAULT, pillarsOpen, resetScreenColsCache, screenColsOf, setScreenCols } from "../../../lib/screenCols";
import { NO_TOOLS_BUTTON } from "../../mobile/MobileApp";
import { MINUS } from "../../../lib/format";

const P = (id: string, name: string, group: string, o = {}) => ({ id, name, group, cardText: name + " text", count: 20, asOf: "2026-12-11", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false, ...o });
const PARTS = [{ n: 1, title: "Fundamentals", text: "On Strong results, sound fundamentals." }, { n: 2, title: "Against the market", text: "Ahead of the Nifty 500 over 6 months." }, { n: 3, title: "The chart", text: "On a Setups or Chart patterns list in the last 5 sessions." }];
const LIST = { asOf: "2026-12-11", tab: "advanced", groups: [
  { id: "top-rated", name: "Top rated", featured: true, presets: [P("highest-rated-large", "Highest-rated large caps", "top-rated"), P("hm", "Highest-rated mid caps", "top-rated")] },
  { id: "trend", name: "Momentum", featured: true, presets: [P("momentum-leaders", "Momentum leaders", "trend", { count: 60 })] },
  { id: "combined", name: "All-rounders", featured: true, isNew: true, presets: [
    P("combined-quality-momentum", "Quality momentum", "combined", { isNew: true, number: 1, parts: PARTS, listText: "12 pass · new list" }),
    P("combined-growth-fair-price", "Growth at a fair price", "combined", { isNew: true, number: 2 }), P("combined-low-risk-leaders", "Low-risk leaders", "combined", { isNew: true, number: 3 }),
    P("combined-strong-results-setup", "Strong results with a setup", "combined", { isNew: true, number: 4 })] },
  { id: "growth", name: "Growth", presets: [P("strong-results", "Strong results", "growth"), P("fresh-results", "Fresh results", "growth", { count: 0 })] },
] };
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const BASE = [col("rank", "#", "num0", "Company"), col("name", "Company", "text", "Company", "left"), col("price", "Close (₹)", "num2", "Price & size"), col("ret_1d", "Day", "pct", "Price & size"),
  col("market_cap", "Market cap (Rs Cr)", "cr", "Price & size"), col("prism_final", "Prism", "score", "FinLit Prism"), col("prism_fundamental", "Growth & Profitability", "score", "FinLit Prism"),
  col("prism_valuation", "Valuation", "score", "FinLit Prism"), col("prism_quality", "Quality", "score", "FinLit Prism"), col("prism_risk", "Risk", "score", "FinLit Prism"),
  col("prism_st_score", "Short term", "score", "Technical views"), col("prism_lt_score", "Long term", "score", "Technical views"),
  col("ret_6m", "6-month return", "pct", "Returns"), col("pct_from_high", "Down from 52-week high", "pct_down", "Returns"),
  col("added_on", "Added", "date", "On this list", "left"), col("since_added_pct", "Since added", "since", "On this list")];
const AR_COLS = [col("ar_fund", "Fundamentals", "text", "This screen", "left"), col("ret_6m", "6 months", "pct", "This screen"), col("pct_from_high", "From high", "pct_down", "This screen"),
  col("ar_setups", "Setup or pattern", "text", "This screen", "left"), col("ar_on", "On how many", "text", "This screen", "left"), col("cls_industry", "Industry", "text", "This screen", "left")];
const RESULT_COLS = [col("verdict", "Result", "text", "This screen", "left"), col("q_sales_yoy", "Sales vs a year ago", "pct", "This screen"), col("q_profit_yoy", "Profit vs a year ago", "pct", "This screen")];
const VERDICTS = ["Strong", "Good", "In line", "Weak", "Poor", "Loss", null];
const TRENDS = [70, 30, 0, -30, -70];
const row = (i: number, extra: Partial<PresetRow> = {}): PresetRow => ({ symbol: `S${String(i).padStart(2, "0")}`, name: `Company ${i}`, rank: i + 1, price: 1000 - i * 10, ret_1d: 1, market_cap: 80000 - i * 1000,
  prism_final: 60 + (i % 30), prism_label: i % 3 ? "Healthy" : "Average", prism_fundamental: 70 + (i % 20), prism_valuation: 50 + (i % 30), prism_quality: 60 + (i % 25), prism_risk: 55 + (i % 30),
  prism_st_score: TRENDS[i % 5], prism_lt_score: TRENDS[(i + 2) % 5], ret_6m: 40 - i, pct_from_high: i % 7 ? -(i % 9) : 0, added_on: "2026-12-01", since_added_pct: 2, cls_industry: `Industry ${i % 4}`,
  lead: i % 2 ? "leader" : null, verdict: VERDICTS[i % 7], q_sales_yoy: 12 + i, q_profit_yoy: 20 + i, ar_setups: i % 3 ? ["Daily base", "Flag"] : [], ar_on: i % 2 ? [1, 3] : [1], ...extra } as PresetRow);
const ALL60 = Array.from({ length: 60 }, (_, i) => row(i));
function detail(id: string, url: URL) {
  const cols = id.startsWith("combined") ? [...BASE.filter((c) => !["ret_6m", "pct_from_high"].includes(c.key)), ...AR_COLS] : id === "strong-results" ? [...BASE, ...RESULT_COLS] : BASE;
  const all = ROWS_FOR[id] ?? (id === "fresh-results" ? [] : id === "momentum-leaders" ? ALL60 : ALL60.slice(0, 12));
  const q = (url.searchParams.get("q") ?? "").toUpperCase();
  const avail = q ? all.filter((r) => r.symbol.includes(q)) : all;
  const off = Number(url.searchParams.get("offset") ?? 0), lim = Number(url.searchParams.get("limit") ?? 25);
  const rows = avail.slice(off, off + lim);
  const name = LIST.groups.flatMap((g) => g.presets).find((p) => p.id === id)?.name ?? id;
  return { id, name, asOf: "2026-12-11", count: all.length, shown: rows.length, cardText: "Card text", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: ["Rule one"],
    columns: cols, rows, chips: [], pageSize: 25, offset: off, available: avail.length, hasMore: off + rows.length < avail.length, emptyText: id === "fresh-results" ? "No company has a fresh result that passes tonight." : undefined,
    list: { date: "2026-12-11", latest: "2026-12-11", count: all.length, joined: 1, left: 0, prev: "2026-12-10", first: "2026-11-11", rulesUpdated: false },
    facets: { sizes: { Large: 10, Mid: 2 }, sectors: [], macros: [], nsecs: [], industries: [], ratings: { strong: 3, healthy: 5, average: 2, weak: 1, poor: 0, notrated: 0 },
      trend: { st: { su: 1, u: 2, s: 3, d: 1, sd: 1 }, lt: { su: 1, u: 2, s: 3, d: 1, sd: 1 } }, strong: 3, new: 1, ahead: 4, fno: 2, liquid: 5, nse: 12, bse: 0, sag: 1, plead: 2 },
    ...(id.startsWith("combined") ? { listText: "12 pass · new list", parts: PARTS } : {}), ...EXTRA };
}
let calls: string[] = [];
let EXTRA: Record<string, unknown> = {};
let ROWS_FOR: Record<string, PresetRow[]> = {};      // a test's own rows for a list      // fields a test adds to every list it serves (the merged backend's extras: waiting, nifty500Day ...)
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); resetScreenColsCache(); calls = []; EXTRA = {}; ROWS_FOR = {};
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    calls.push(u);
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    const url = new URL(u, "http://x");
    if (/\/history/.test(u)) return ok({ sessions: [{ date: "2026-12-11", count: 0, rulesUpdated: false, status: "latest" }, { date: "2026-12-09", count: 3, rulesUpdated: false, status: "saved" }, { date: "2026-12-08", count: 2, rulesUpdated: false, status: "saved" }] });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-13" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    const m = /\/api\/screener\/presets\/([a-z-]+)$/.exec(url.pathname);
    if (m && m[1] !== "list") return ok(detail(m[1], url));
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({ rows: [] });
  }));
});
afterEach(cleanup);

const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.search}</output>; };
const Page = ({ first = false }: { first?: boolean }) => { const r = usePresetRoute(); return <>{first && <OpenFirst r={r} />}{r.id ? <PresetPage route={r} /> : <><ScreensStrip route={r} /><p>All companies</p></>}</>; };
const OpenFirst = ({ r }: { r: ReturnType<typeof usePresetRoute> }) => { useOpenFirstList(r); return null; };
const mount = (qs = "", first = false) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page first={first} /><Where /></MemoryRouter></QueryClientProvider>);
const loc = () => new URLSearchParams(screen.getByTestId("loc").textContent ?? "");
const table = () => document.querySelector<HTMLTableElement>("table.psx3-t")!;
const headRow = () => [...table().tHead!.rows[1].cells];
const heads = () => headRow().map((c) => (c.querySelector("button")?.textContent ?? c.textContent!).replace(/[↕▲▼]/g, "").replace(/\s+/g, " ").trim());
const syms = () => [...table().tBodies[0].rows].map((r) => /S\d\d/.exec(r.cells[1].textContent!)?.[0]);
const openList = async (qs: string) => { mount(qs); await screen.findByRole("table"); };

describe("A1: the page opens on Top rated with its first list open", () => {
  it("the bare address opens the first group's first list; ?all=1 keeps the all-companies page", async () => {
    mount("", true);
    await screen.findByRole("table");
    expect(loc().get("preset")).toBe("highest-rated-large");
    cleanup();
    mount("?all=1", true);
    expect(await screen.findByText("All companies")).toBeTruthy();
  });
  it("the group order follows the server: Top rated, Momentum, All-rounders, then the rest; All-rounders shows NEW on its one-line button", async () => {
    mount("?all=1");
    const tabs = await screen.findAllByRole("tab");
    expect(tabs.map((t) => t.textContent!.replace(/\d+/g, "").replace(/\s*new\s*$/i, "").trim())).toEqual(["Top rated", "Momentum", "All-rounders", "Growth"]);
    expect(tabs[2].textContent).toMatch(/All-rounders.*New|All-rounders.*NEW/i);
  });
});

describe("A4, A5: cards fill the row and are compact", () => {
  it("6 or fewer lists make one row; 7 is 4 + 3; 12 is 6 + 6; at most 4 below 1200 px and 3 below 900 px", () => {
    expect([1, 4, 6, 7, 12].map((n) => cardCols(n, 1440))).toEqual([1, 4, 6, 4, 6]);
    expect(cardCols(7, 1100)).toBe(4); expect(cardCols(5, 1100)).toBe(3); expect(cardCols(4, 1100)).toBe(4);
    expect(cardCols(7, 800)).toBe(3); expect(cardCols(4, 800)).toBe(2);
  });
  it("an All-rounders card: '1. Quality momentum', then 'NN pass' and its pill; the open one says Showing", async () => {
    await openList("?preset=combined-quality-momentum");
    const card = screen.getByText(/^1\. Quality momentum/).closest("button")!;
    expect(card.querySelector(".fl-cline .fl-pass")!.textContent).toBe("20 pass");
    expect(card.className).toContain("is-on");
    expect(card.querySelector(".fl-cta-s")!.textContent).toBe("Showing");
    expect(document.querySelector(".p1-hint")!.textContent).toContain("All-rounders has 4 lists: the first is open below. Pick another here.");
  });
});

describe("B8: menus close on a press outside, stay open on a press inside, and on Escape", () => {
  const Probe = () => {
    const [open, setOpen] = useState(true); const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
    useOutside(open, [box, btn], () => setOpen(false));
    return <><button ref={btn} type="button" onClick={() => setOpen(true)}>Open</button>{open && <div ref={box} data-testid="menu"><input aria-label="inside" /></div>}<p>outside</p></>;
  };
  it("useOutside: pointerdown inside keeps it; on the button keeps it; outside closes", () => {
    render(<Probe />);
    fireEvent.pointerDown(screen.getByLabelText("inside"));
    expect(screen.queryByTestId("menu")).toBeTruthy();
    fireEvent.pointerDown(screen.getByRole("button", { name: "Open" }));
    expect(screen.queryByTestId("menu")).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("outside"));
    expect(screen.queryByTestId("menu")).toBeNull();
  });
  it("Columns: a press inside keeps it, Escape closes it, a touch outside closes it", () => {
    render(<><ColumnsButton sections={[{ title: "In this table", items: [{ id: "x", label: "Trend readings", say: "say", checked: false, set: () => undefined }] }]} added={0} /><p>away</p></>);
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.pointerDown(screen.getByRole("checkbox"));
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.touchStart(screen.getByText("away"));
    expect(screen.queryByRole("dialog", { name: "Columns" })).toBeNull();
  });
  it("an i note closes on a press outside and stays on a press inside", () => {
    render(<><PsxInfo label="Thing" text={<span>Note words</span>} /><p>away</p></>);
    fireEvent.click(screen.getByRole("button", { name: "About Thing" }));
    fireEvent.pointerDown(screen.getByText("Note words"));
    expect(screen.queryByText("Note words")).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("away"));
    expect(screen.queryByText("Note words")).toBeNull();
  });
  it("a filter menu on the page: inside keeps it, outside closes it, Escape closes it", async () => {
    await openList("?preset=momentum-leaders");
    const b = screen.getByRole("button", { name: /^Prism score/ });
    fireEvent.click(b);
    const from = screen.getByLabelText("Prism from");
    fireEvent.pointerDown(from);
    expect(screen.queryByLabelText("Prism from")).toBeTruthy();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByLabelText("Prism from")).toBeNull();
    fireEvent.click(b);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByLabelText("Prism from")).toBeNull();
  });
});

describe("B9: the Prism score range check", () => {
  it("rangeOk: From must be lower than To", () => {
    expect([rangeOk([10, 20]), rangeOk([20, 10]), rangeOk([20, 20]), rangeOk([null, 10]), rangeOk([10, null])]).toEqual([true, false, false, true, true]);
  });
  it("on the page: From 70, To 40 says 'From must be lower than To' and the filter is not applied", async () => {
    await openList("?preset=momentum-leaders");
    fireEvent.click(screen.getByRole("button", { name: /^Prism score/ }));
    fireEvent.change(screen.getByLabelText("Prism from"), { target: { value: "70" } });
    fireEvent.change(screen.getByLabelText("Prism to"), { target: { value: "40" } });
    expect(screen.getByRole("alert").textContent).toBe(RANGE_ERROR);
    expect(screen.getByLabelText("Prism from").getAttribute("aria-invalid")).toBe("true");
    await act(async () => undefined);
    expect(loc().get("zmin")).toBeNull();          // the half-typed 70 with no To was a valid range; 70 to 40 is not, so nothing is applied
    fireEvent.change(screen.getByLabelText("Prism to"), { target: { value: "90" } });
    expect(screen.queryByRole("alert")).toBeNull();
    await act(async () => undefined);
    expect(loc().get("zmin")).toBe("70");
  });
});

describe("B10: a button that is off says why in the page", () => {
  it("Compare with one company ticked: the reason sits beside the button", async () => {
    await openList("?preset=momentum-leaders");
    fireEvent.click(table().tBodies[0].rows[0].querySelector<HTMLInputElement>("input[type=checkbox]")!);
    const bar = screen.getByRole("toolbar", { name: "Selected companies" });
    expect((within(bar).getByRole("button", { name: "Compare" }) as HTMLButtonElement).disabled).toBe(true);
    expect(bar.querySelector(".psx3-selwhy")!.textContent).toBe("Select 2 or more to compare");
  });
});

describe("C11, C31: the header", () => {
  it("the live group and column classes; the screen's own columns last; only a label over 12 characters wraps", async () => {
    await openList("?preset=strong-results");
    const groups = [...table().tHead!.rows[0].cells].map((c) => c.className.match(/psx3-g-\w+/)?.[0] ?? null).filter(Boolean);
    expect(groups).toEqual(["psx3-g-price", "psx3-g-score", "psx3-g-list", "psx3-g-screen"]);
    expect(headRow().find((c) => c.classList.contains("fl-pf"))).toBeTruthy();
    expect(headRow().filter((c) => c.classList.contains("psx3-c-tech")).length).toBe(2);
    expect(headRow().filter((c) => c.classList.contains("fl-ss")).length).toBeGreaterThan(0);
    expect(headRow().at(-1)!.className).toContain("psx3-c-screen");
    for (const b of table().tHead!.rows[1].querySelectorAll("button[aria-label^='Sort by']")) {
      const words = b.firstChild!.textContent!.trim();
      if (words !== "Prism Fundamental") expect(words.length).toBeLessThanOrEqual(14);     // the pack's own two-line label (C11)
      expect(b.classList.contains("psx3-hw")).toBe(words.length > 12);
    }
    const g = screen.getByRole("button", { name: "Sort by Sales vs a year ago" });
    expect(g.textContent).toMatch(/^Sales growth/); expect(g.getAttribute("title")).toBe("Sales vs a year ago");
  });
  it("headingWraps and wraps: over 12 characters only", () => {
    expect([headingWraps("Close (₹) ↕"), headingWraps("Prism Fundamental ↕"), headingWraps("Since added ▲")]).toEqual([false, true, false]);
    expect([wraps("On how many"), wraps("Setup or pattern")]).toEqual([false, true]);
    expect([shortLabel("Down from 52-week high"), shortLabel("Screen it came from"), shortLabel("Since it joined")]).toEqual(["From high", "Came from", "Gain"]);
    const js = readFileSync(join(__dirname, "screenTable.ts"), "utf8");
    expect(js).not.toMatch(/scrollWidth > max/);
  });
  it("the result verdict is a badge in the Results page's colours, and a blank says why", () => {
    const { container } = render(<>{["Strong", "Good", "In line", "Weak", "Poor", "Loss"].map((v) => <VerdictBadge key={v} v={v as never} />)}</>);
    expect([...container.querySelectorAll(".fl-vd")].map((b) => [b.className, b.textContent])).toEqual([
      ["fl-vd fl-vd-strong", "Strong"], ["fl-vd fl-vd-good", "Good"], ["fl-vd fl-vd-in-line", "In line"], ["fl-vd fl-vd-weak", "Weak"], ["fl-vd fl-vd-poor", "Poor"], ["fl-vd fl-vd-loss", "Loss"]]);
    const css = readFileSync(join(__dirname, "../../../styles/adv659.css"), "utf8"), tokens = readFileSync(join(__dirname, "../../../styles/ui-tokens.css"), "utf8");
    expect(css).toMatch(/\.fl-vd-strong \{ color: var\(--ui-a659-0c4f2b\); background: var\(--ui-a659-cdeeda\); \}/);
    expect(css).toMatch(/\.fl-vd-loss \{ color: var\(--ui-a659-70111b\); background: var\(--ui-a659-f8d0d2\); \}/);
    expect(tokens).toMatch(/--ui-a659-0c4f2b: #0c4f2b; --ui-a659-cdeeda: #cdeeda;/);
    const dash = render(<>{verdictCell(null)}</>).container.querySelector(".psx-dash")!;
    expect(dash.getAttribute("title")).toBeTruthy();
  });
});

describe("C12, C15, C16: one colour across, the level bar under its badge, the rank kept on hover", () => {
  it("the stylesheet keeps the rank visible on row hover and the badge relative", () => {
    const css = readFileSync(join(__dirname, "../../../styles/adv659.css"), "utf8");
    expect(css).toMatch(/td\.psx-n:not\(:has\(\.psx-pick:checked\)\) > :not\(\.psx-pick\) \{ visibility: visible; \}/);
    expect(css).toMatch(/\.psx3-t \.sc, \.psx-screen \.sc[^{]*\{ position: relative; \}/);
    expect(css).toMatch(/td\.psx3-c-screen[^{]*\{ background-image: none; \}/);
  });
});

describe("C13: each list's default columns", () => {
  const C = (key: string, band: string, label = key) => ({ key, label, format: "num1", align: "right", band }) as PresetColumn;
  const cols = [C("price", "Price & size"), C("prism_final", "FinLit Prism"), C("prism_fundamental", "FinLit Prism"), C("prism_st_score", "Technical views"), C("prism_lt_score", "Technical views"),
    C("since_added_pct", "On this list"), C("prism_st", "This screen", "Short-term view"), C("prism_lt", "This screen", "Long-term view"), C("ar_on", "This screen")];
  it("the two 'Uptrend on both views' lists show Short term and Long term as their own columns", () => {
    const out = screenDefaults(cols.slice(0, 8), "both-views-positive", "Momentum");
    expect(out.map((c) => c.key)).toEqual(["price", "prism_final", "prism_fundamental", "since_added_pct", "prism_st", "prism_lt"]);
    expect(out.slice(-2).map((c) => c.label)).toEqual(["Short term", "Long term"]);
  });
  it("All-rounders: Close, Prism Fundamental and the screen's own columns only", () => {
    expect(screenDefaults(cols, "combined-quality-momentum", "All-rounders").map((c) => c.key)).toEqual(["price", "prism_final", "prism_st", "prism_lt", "ar_on"]);
  });
  it("the 4 pillars fold on every list but the four Top rated cap lists", () => {
    expect([...PILLARS_OPEN_BY_DEFAULT].sort()).toEqual(["highest-rated-large", "highest-rated-micro", "highest-rated-mid", "highest-rated-small"]);
    expect([pillarsOpen(null, "highest-rated-large"), pillarsOpen(null, "momentum-leaders"), pillarsOpen(false, "highest-rated-large"), pillarsOpen(true, "momentum-leaders")]).toEqual([true, false, false, true]);
  });
});

describe("C14: the 4 pillars fold", () => {
  it("the button under Prism Fundamental: aria-expanded, the two words, and the choice kept across screens", async () => {
    await openList("?preset=highest-rated-large");
    const fold = () => document.querySelector<HTMLButtonElement>(".fl-fold")!;
    expect(fold().getAttribute("aria-expanded")).toBe("true");
    expect(fold().textContent).toBe("hide the 4 pillars ←");
    expect(heads()).toEqual(expect.arrayContaining(["Growth", "Valuation", "Quality", "Risk"]));
    fireEvent.click(fold());
    expect(fold().getAttribute("aria-expanded")).toBe("false");
    expect(fold().textContent).toBe("from the 4 pillars →");
    expect(heads()).not.toContain("Valuation");
    cleanup(); resetScreenColsCache();
    await openList("?preset=hm");
    expect(fold().getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(fold());
    cleanup(); resetScreenColsCache();
    await openList("?preset=momentum-leaders");
    expect(fold().getAttribute("aria-expanded")).toBe("true");
    expect(heads()).toContain("Valuation");
  });
});

describe("C17: a sort covers the whole list", () => {
  it("on a list of 60, a sort reads the whole list once and the first page is the top 25 of all 60", async () => {
    await openList("?preset=momentum-leaders");
    expect(syms().slice(0, 2)).toEqual(["S00", "S01"]);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Close (₹)" }));        // the first click on a number sorts high to low; a second low to high
    fireEvent.click(screen.getByRole("button", { name: "Sort by Close (₹)" }));
    await screen.findByText(/S59/);
    expect(calls.some((c) => /momentum-leaders\?.*limit=2000/.test(c))).toBe(true);
    expect(syms()[0]).toBe("S59");
    expect(syms()).toHaveLength(25);
    expect(loc().get("sort")).toMatch(/^price\.(asc|desc)$/);
  });
  it("trend labels and verdicts sort in their order, not alphabetically; blanks last", () => {
    const rows = ["Sideways", "Strong uptrend", "Downtrend", null, "Uptrend", "Strong downtrend"].map((v, i) => ({ symbol: String(i), st: v }) as unknown as PresetRow);
    expect(sortPresetRows(rows, { key: "st", dir: -1 }).map((r) => r.st)).toEqual(["Strong uptrend", "Uptrend", "Sideways", "Downtrend", "Strong downtrend", null]);
    const vs = ["Weak", "Strong", "In line", "Loss", "Good", "Poor"].map((v, i) => ({ symbol: String(i), verdict: v }) as unknown as PresetRow);
    expect(sortPresetRows(vs, { key: "verdict", dir: -1 }).map((r) => r.verdict)).toEqual(["Strong", "Good", "In line", "Weak", "Poor", "Loss"]);
    const co = [{ symbol: "B", name: "Beta" }, { symbol: "A", name: "Alpha" }] as PresetRow[];
    expect(sortPresetRows(co, { key: "name", dir: 1 }).map((r) => r.symbol)).toEqual(["A", "B"]);
  });
});

describe("C18: columns saved per screen", () => {
  it("each screen has its own columns, with a reset", () => {
    setScreenCols("a", { on: ["ind"], show: { rank: false, trnum: false, fund: true, tech: true } });
    expect(screenColsOf("a").on).toEqual(["ind"]);
    expect(screenColsOf("b").on).toEqual([]);
    setScreenCols("a", null);
    expect(screenColsOf("a").on).toEqual([]);
  });
});

describe("C19: Expand", () => {
  it("'Expand' opens every row over the window with an 'Every column' switch; Escape closes it", async () => {
    await openList("?preset=momentum-leaders");
    fireEvent.click(screen.getByRole("button", { name: /^Expand$/ }));
    const dlg = await screen.findByRole("dialog", { name: /full table/ });
    const sw = within(dlg).getByRole("switch", { name: "Every column" }) as HTMLInputElement;
    expect(sw.checked).toBe(true);
    await within(dlg).findByText(/S59/);
    expect(dlg.querySelectorAll("tbody tr")).toHaveLength(60);
    expect(within(dlg).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(expect.arrayContaining([expect.stringMatching(/^Valuation/)]));
    fireEvent.click(sw);
    expect(within(dlg).queryAllByRole("columnheader").some((h) => /^Valuation/.test(h.textContent!))).toBe(false);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /full table/ })).toBeNull();
  });
});

describe("D20: the List + chart key column", () => {
  const show = (r: PresetRow, c: PresetColumn) => String(r[c.key]);
  const d = (id: string, columns: PresetColumn[] = [], keyCol?: string) => ({ id, columns, keyCol });
  it("All-rounders 1 to 4: 6 months, Growth, Risk score, Result", () => {
    expect(["combined-quality-momentum", "combined-growth-fair-price", "combined-low-risk-leaders", "combined-strong-results-setup"].map((id) => keySpec(d(id), null, show)!.header))
      .toEqual(["6 months", "Growth", "Risk score", "Result"]);
    const r = row(1);
    expect(keySpec(d("combined-growth-fair-price"), null, show)!.line2(r)).toBe("Valuation 51 · 6M +39.0%");
    expect(keySpec(d("combined-low-risk-leaders"), null, show)!.line2(r)).toBe("6M +39.0% · Quality 61");
    expect(keySpec(d("combined-strong-results-setup"), null, show)!.line2(r)).toBe("Daily base · 6M +39.0%");
  });
  it("the changed screens: Result on the results lists, the key column the server names, never Rating status", () => {
    const cols = [col("prism_status", "Rating status", "text", "This screen", "left"), ...RESULT_COLS] as PresetColumn[];
    const k = keySpec(d("strong-results", cols), null, show)!;
    expect(k.header).toBe("Result"); expect(k.key).toBe("verdict");
    expect(k.line2(row(1))).toBe("Sales growth +13.0% · Profit growth +21.0%");
    const inst = [col("inst", "Institutions", "num2", "This screen"), col("fii_chg", "Foreign institutions (points)", "num2", "This screen")] as PresetColumn[];
    expect(keySpec(d("institutions-buying", inst, "inst"), null, show)!.header).toBe("Inst. stake");
    expect(keySpec(d("turnarounds", [col("prism_chg", "Score change", "num1", "This screen")] as PresetColumn[]), null, show)!.line2({ symbol: "X", prism_month_ago: 43, prism_final: 55 } as PresetRow)).toBe("Prism 43 → 55 in a month");
  });
  it("on the page the key column's header and second line show in List + chart", async () => {
    mount("?preset=strong-results&view=list");
    await screen.findByRole("listbox", { name: "Companies on this screen" });
    const f = document.querySelector(".psx-lc-f, .p1m-sc")!;
    expect(document.body.textContent).toContain("Result");
    expect(f.querySelector(".fl-vd, .psx-dash")).toBeTruthy();
    expect(f.querySelector(".fl-k2")!.textContent).toMatch(/^Sales growth \+\d/);
  });
});

describe("E24: the company chart's 3M range", () => {
  it("lastThreeMonths keeps the bars of the last three months", async () => {
    const { lastThreeMonths } = await vi.importActual<typeof import("../ChartPanel")>("../ChartPanel");
    const bars = ["2026-08-01", "2026-09-10", "2026-09-11", "2026-10-01", "2026-12-11"].map((t) => ({ t }));
    expect(lastThreeMonths(bars).map((b) => b.t)).toEqual(["2026-09-11", "2026-10-01", "2026-12-11"]);
  });
});

describe("F27, F28: no-match and empty texts", () => {
  it("a search that finds nobody says so in the pack's words", async () => {
    await openList("?preset=momentum-leaders");
    fireEvent.change(screen.getByLabelText("Search this screen"), { target: { value: "ZZZQ" } });
    expect(await screen.findByText(noMatch("ZZZQ"))).toBeTruthy();
    expect(noMatch("ZZZQ")).toBe("No company on this list matches “ZZZQ”.");
  });
  it("an empty screen says when it is checked again and offers its past lists", async () => {
    mount("?preset=fresh-results");
    expect(await screen.findByText(CHECKED_AGAIN)).toBeTruthy();
    const past = document.querySelector(".fl-pastl")!;
    expect([...past.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["9 Dec · 3 companies", "8 Dec · 2 companies"]);
    fireEvent.click(past.querySelector("button")!);
    await act(async () => undefined);
    expect(loc().get("as_on")).toBe("2026-12-09");
  });
});

describe("F29: the link keeps screen, view, date, filters, sort and page", () => {
  it("stateParams and the readers round-trip", () => {
    const bar = { ...NO_BAR, q: "AB", sizes: ["Large"], rg: { z: [60, 90] as [number, number] } };
    const n = stateParams(new URLSearchParams("preset=x"), { bar, view: "list", asOn: "2026-12-09", sort: { key: "ret_6m", dir: -1 }, page: 2 });
    expect(n.get("preset")).toBe("x"); expect(n.get("view")).toBe("list"); expect(n.get("as_on")).toBe("2026-12-09"); expect(n.get("sort")).toBe("ret_6m.desc"); expect(n.get("page")).toBe("2");
    expect(barFromParams(n)).toMatchObject({ q: "AB", sizes: ["Large"], rg: { z: [60, 90] } });
    expect(sortFromParams(n)).toEqual({ key: "ret_6m", dir: -1 }); expect(pageFromParams(n)).toBe(2);
    expect(presetParams(n, "y", null, null).get("sort")).toBeNull();           // another screen starts with its own order and filters
  });
  it("a link with filters, sort and page opens the list that way and keeps them in the address", async () => {
    await openList("?preset=momentum-leaders&size=Large&sort=price.asc&page=2");
    expect(loc().get("size")).toBe("Large"); expect(loc().get("sort")).toBe("price.asc"); expect(loc().get("page")).toBe("2");
    expect(calls.some((c) => /momentum-leaders\?.*size=Large/.test(c))).toBe(true);
    expect(screen.getByRole("columnheader", { name: /Close/ }).getAttribute("aria-sort")).toBe("ascending");
    expect(document.querySelector(".psx-pg-t")!.textContent).toMatch(/^Showing 26–50/);
  });
  it("the view is in the address: List + chart from a link, and a click writes it", async () => {
    await openList("?preset=momentum-leaders");
    fireEvent.click(screen.getByRole("button", { name: "Charts" }));
    await act(async () => undefined);
    expect(loc().get("view")).toBe("charts");
  });
});

describe("C13: a table that would scroll sideways at the desktop is drawn tight", () => {
  const boxOf = (natural: number, tight: number, width: number) => {
    const mark = document.createElement("div"), box = document.createElement("div");
    box.innerHTML = '<table class="psx3-t psx3-one"><thead><tr class="psx3-c"><th><button>Close</button></th></tr></thead><tbody><tr><td>1</td></tr></tbody></table>';
    mark.appendChild(box); document.body.appendChild(mark);
    Object.defineProperty(box, "clientWidth", { get: () => width });
    Object.defineProperty(box, "scrollWidth", { get: () => Math.max(width, mark.classList.contains(FIT_TIGHT) ? tight : natural) });
    return { mark, box };
  };
  it("sets fl-tight when the columns are wider than the box, and keeps it while tight fits", () => {
    const { mark, box } = boxOf(1300, 1200, 1230);
    const off = attachScreenTable(box, mark);
    expect(mark.classList.contains(FIT_TIGHT)).toBe(true);
    off(); mark.remove();
  });
  it("leaves a table that fits as it is", () => {
    const { mark, box } = boxOf(1100, 1000, 1230);
    const off = attachScreenTable(box, mark);
    expect(mark.classList.contains(FIT_TIGHT)).toBe(false);
    off(); mark.remove();
  });
  it("the stylesheet: tight puts the sort arrow under its one-line label, and plain text cells wrap", () => {
    const css = readFileSync(join(process.cwd(), "src/styles/adv659.css"), "utf8");
    expect(css).toMatch(/\.fl-tight table\.psx3-t\.psx3-one thead tr\.psx3-c th button\[aria-label\^="Sort by"\] \{ width: min-content; flex-wrap: wrap;/);
    expect(css).toMatch(/td\.fl-w-mid \{ min-width: 120px; max-width: 170px;/);
    expect(css).toMatch(/td\.fl-w-pulse \{ min-width: 90px; max-width: 120px;/);
    expect(css).toMatch(/td\.fl-w-setup \{ min-width: 170px; max-width: 200px;/);
  });
});

describe("31 and 09-s3: short headers", () => {
  it("every column of every list (the backend registry, e2e/presets659.json) and every key header is 14 characters or less; the pack's own words excepted", () => {
    const F = JSON.parse(readFileSync(join(process.cwd(), "e2e/presets659.json"), "utf8")) as { std: string[][]; groups: { lists: { cols: (number | string[])[] }[] }[] };
    const labels = new Set<string>([...F.std.map((c) => c[1]), ...F.groups.flatMap((g) => g.lists.flatMap((l) => l.cols.filter((c): c is string[] => Array.isArray(c)).map((c) => c[1])))]);
    const PACK = new Set(["Prism Fundamental", "Setup or pattern"]);
    const long = [...labels].map(shortLabel).filter((t) => !PACK.has(t) && t.length > 14);
    expect(long).toEqual([]);
    expect(Object.values(KEY_HEADER).map((k) => k.header).filter((t) => t.length > 14)).toEqual([]);
  });
});

describe("09-ph1, 09-s36: an i's note opens on screen", () => {
  const rect = (l: number, t: number, w: number, h: number) => ({ left: l, top: t, right: l + w, bottom: t + h, width: w, height: h, x: l, y: t, toJSON: () => ({}) }) as DOMRect;
  it("near the bottom of the window it opens above its i; near the right edge it moves in 8 px from it", () => {
    const anchor = document.createElement("button"), note = document.createElement("span");
    note.style.position = "absolute"; document.body.append(anchor, note);
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 900 });
    anchor.getBoundingClientRect = () => rect(1300, 800, 18, 18);
    note.getBoundingClientRect = () => (note.classList.contains(NOTE_UP) ? rect(1200, 600, 260, 190) : rect(1200, 830, 260, 190));
    const out = placeNote(note, anchor);
    expect(out.up).toBe(true);
    expect(note.classList.contains(NOTE_UP)).toBe(true);
    const vw = document.documentElement.clientWidth || window.innerWidth;
    expect(out.dx).toBe(vw - 8 - 1460);
    expect(note.style.marginLeft).toBe(`${vw - 8 - 1460}px`);
    anchor.remove(); note.remove();
  });
  it("a phone's bottom sheet (position fixed) is left as it is", () => {
    const anchor = document.createElement("button"), note = document.createElement("span");
    note.style.position = "fixed"; document.body.append(anchor, note);
    expect(placeNote(note, anchor)).toEqual({ up: false, dx: 0 });
    anchor.remove(); note.remove();
  });
  it("a click that comes with the hover that opened the note pins it open (it used to close it at once)", async () => {
    render(<P1Info label="the broad market line">How the typical NSE stock is doing.</P1Info>);
    const b = screen.getByRole("button", { name: "About the broad market line" });
    fireEvent.pointerEnter(b, { pointerType: "mouse" }); fireEvent.click(b);
    await act(async () => undefined);
    expect(screen.getByRole("note").textContent).toBe("How the typical NSE stock is doing.");
    expect(b.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(b);
    expect(screen.queryByRole("note")).toBeNull();
  });
});

describe("B7, B10: Save screen", () => {
  it("is not there on a list as it opens", async () => {
    await openList("?preset=momentum-leaders");
    expect(screen.queryByRole("button", { name: "Save screen" })).toBeNull();
  });
  it("shows once a filter or a sort is on, off, with the reason on the page (not only on hover)", async () => {
    await openList("?preset=momentum-leaders&size=Large&sort=price.asc");
    const b = screen.getByRole("button", { name: "Save screen" }) as HTMLButtonElement;
    expect(b.disabled).toBe(true);
    const why = document.getElementById(b.getAttribute("aria-describedby")!)!;
    expect(why.textContent).toBe(SAVE_OFF);
    expect(why.closest(".psx3-tools")).not.toBeNull();
    expect(SAVE_OFF).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
  });
});

describe("Backend #1529 shapes: waiting, verdict_rank, ar_fund_lines, ar_on_lines", () => {
  const WAIT = "Waiting for today's Nifty 500 close";
  it("a screen that needs the Nifty 500 says so while it waits, over the last list it keeps", async () => {
    EXTRA = { waiting: WAIT, nifty500_6m: null, nifty500Day: null, dataDates: { prices: "2026-12-11", setups: null, sectors: null, rotation: null, prism: "2026-12-11", nifty500: null } };
    await openList("?preset=combined-quality-momentum");
    const note = screen.getByText(WAIT);
    expect(note.getAttribute("role")).toBe("status");
    expect(table()).toBeTruthy();
  });
  it("no note when the close is in", async () => {
    EXTRA = { nifty500_6m: 12.4, nifty500Day: "2026-12-11" };
    await openList("?preset=combined-quality-momentum");
    expect(screen.queryByText(WAIT)).toBeNull();
  });
  it("an empty list that waits says why it is empty", async () => {
    EXTRA = { waiting: WAIT, emptyText: undefined };
    mount("?preset=fresh-results");
    expect(await screen.findByText(WAIT)).toBeTruthy();
    expect(screen.queryByText("No company meets every rule today.")).toBeNull();
  });
  it("the Result column sorts on verdict_rank (Strong 5 ... Poor 1, Loss 0); a row with no verdict goes last", () => {
    const rs = [["Good", 4], ["Loss", 0], ["Strong", 5], [null, null], ["Poor", 1]].map(([v, n], i) => ({ symbol: String(i), verdict: v, verdict_rank: n }) as unknown as PresetRow);
    expect(sortPresetRows(rs, { key: "verdict", dir: -1 }).map((r) => r.verdict)).toEqual(["Strong", "Good", "Poor", "Loss", null]);
    expect(sortPresetRows(rs, { key: "verdict", dir: 1 }).map((r) => r.verdict)).toEqual(["Loss", "Poor", "Good", "Strong", null]);
    const odd = [{ symbol: "a", verdict: "Zeta", verdict_rank: 1 }, { symbol: "b", verdict: "Alpha", verdict_rank: 3 }] as unknown as PresetRow[];
    expect(sortPresetRows(odd, { key: "verdict", dir: -1 }).map((r) => r.symbol)).toEqual(["b", "a"]);      // the number, not the word
  });
  it("On how many sorts on ar_on_n", () => {
    const rs = [{ symbol: "a", ar_on: [1], ar_on_n: 1 }, { symbol: "b", ar_on: [1, 2, 4], ar_on_n: 3 }, { symbol: "c", ar_on: [2, 3], ar_on_n: 2 }] as unknown as PresetRow[];
    expect(sortPresetRows(rs, { key: "ar_on", dir: -1 }).map((r) => r.symbol)).toEqual(["b", "c", "a"]);
  });
  it("Fundamentals shows the server's two lines (ar_fund is the number it sorts on); On how many shows ar_on_lines", () => {
    const r = { symbol: "X", ar_fund: 71, ar_fund_lines: ["Risk 71 · Quality 64", "Debt to equity 0.12"], prism_risk: 10, prism_quality: 10 } as unknown as PresetRow;
    expect(arFund(r, "combined-low-risk-leaders")).toEqual(["Risk 71 · Quality 64", "Debt to equity 0.12"]);
    expect(arFund({ ...r, ar_fund_lines: ["Quality 80 · Growth 70", ""] } as PresetRow, "combined-quality-momentum")).toEqual(["Quality 80 · Growth 70", null]);
    expect(arFund({ symbol: "Y", ar_fund: 71, prism_quality: 80, prism_fundamental: 70 } as unknown as PresetRow, "combined-quality-momentum")).toEqual(["Quality 80 · Growth 70", null]);
    expect(onText([1, 3], ["2 of 4", "Screens 1 · 3"])).toEqual(["2 of 4", "Screens 1 · 3"]);
    expect(onText([1, 3], ["0 of 4", ""])).toEqual(["2 of 4", "Screens 1 · 3"]);
  });
  it("the fixture's pattern screens carry their own columns (registry PATTERN_OWN)", () => {
    const F = JSON.parse(readFileSync(join(process.cwd(), "e2e/presets659.json"), "utf8")) as { groups: { lists: { id: string; cols: (number | string[])[] }[] }[] };
    const own = (id: string) => F.groups.flatMap((g) => g.lists).find((l) => l.id === id)!.cols.filter((c): c is string[] => Array.isArray(c) && c[4] === "This screen").map((c) => c[1]);
    expect(own("pattern-tight_range")).toEqual(["Days in range", "Range", "Status"]);
    expect(own("pattern-big_reversal")).toEqual(["Day’s move", "Volume vs avg", "When"]);
    expect(own("pattern-ema50_pullback")).toEqual(["Vs 50-day avg", "6 months", "Status"]);
    expect(own("pattern-shakeout")).toEqual(["Fall to low", "Status"]);
  });
});

describe("Lead review of the shots: the live answer shapes", () => {
  it("the All-rounders number and parts arrive in `meta` (api._card, _with_meta); the page reads them at the top", () => {
    const parts = [{ n: 1, title: "Fundamentals", text: "x" }];
    expect(liftMeta({ id: "a", meta: { number: 3, parts } } as never)).toMatchObject({ number: 3, parts });
    expect(liftMeta({ id: "a", number: 2, meta: { number: 3 } } as never)).toMatchObject({ number: 2 });
    expect(liftMeta({ id: "b" } as never)).toEqual({ id: "b" });
  });
  it("the list's cards and the open screen read meta: the screen's i shows its three parts", async () => {
    vi.mocked(fetch).mockImplementation((async (u: string) => {
      const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
      const url = new URL(u, "http://x");
      if (/\/history|\/left|\/prices/.test(u)) return ok({ sessions: [], left: [], counts: { on: 0, upto: 0, after: 0 }, range: "3M", series: {} });
      const m = /\/api\/screener\/presets\/([a-z-]+)$/.exec(url.pathname);
      const strip = (x: Record<string, unknown>) => { const { number, parts, ...rest } = x; return number != null || parts ? { ...rest, meta: { number, parts } } : rest; };
      if (m && m[1] !== "list") return ok(strip(detail(m[1], url) as Record<string, unknown>));
      return ok({ ...LIST, groups: LIST.groups.map((g) => ({ ...g, presets: g.presets.map((x) => strip(x as Record<string, unknown>)) })) });
    }) as typeof fetch);
    await openList("?preset=combined-quality-momentum");
    fireEvent.click(screen.getAllByRole("button", { name: /Quality momentum/ }).find((b) => b.classList.contains("psx-i") || b.className.includes("info"))!);
    expect(await screen.findByText(PARTS[1].text)).toBeTruthy();
  });
  it("the summary strip counts the peer leaders the server sends (sr_peer Leader / sr_lead 1)", () => {
    const rs = [{ symbol: "a", sr_peer: "Leader", sr_lead: 1 }, { symbol: "b", sr_peer: "In line", sr_lead: 0 }, { symbol: "c", sr_lead: 1 }] as unknown as PresetRow[];
    expect(arSummary(rs).leaders).toBe(2);
  });
  it("17 Dec: the summary strip counts Healthy or Strong from the Prism score when a row carries no label, the word its badge shows", () => {
    const rs = [{ symbol: "MENONBE", prism_final: 68 }, { symbol: "b", prism_final: 82 }, { symbol: "c", prism_final: 64.9 }, { symbol: "d", prism_final: 64.96 },
      { symbol: "e", prism_final: 40, prism_label: "Healthy" }, { symbol: "f", prism_final: 90, prism_label: "Average" }, { symbol: "g" }, { symbol: "h", prism_label: "NOT RATED" }] as unknown as PresetRow[];
    expect(arSummary(rs).sound).toBe(4);      // 68, 82, 64.96 (reads 65 Healthy, as the badge does) and the stored label Healthy; never 0 over a table of Healthy rows
  });
  it("SPEC 4 cards: Show all NN counts the whole list, not the page of 25, and opens all of it", async () => {
    ROWS_FOR = { "combined-quality-momentum": Array.from({ length: 40 }, (_, i) => row(i)) };
    await openList("?preset=combined-quality-momentum");
    const all = await screen.findByRole("button", { name: "Show all 40" });
    const cards = () => document.querySelectorAll(".fl-arcards li").length;
    expect(cards()).toBe(10);
    fireEvent.click(all);
    expect(cards()).toBe(40);
  });
  it("SPEC 4: an All-rounders list shows the date picker, then NN pass · new list, not the joined and left figures; a strip with the figures bold", async () => {
    await openList("?preset=combined-quality-momentum");
    expect(await screen.findByRole("group", { name: "List as on" })).toBeTruthy();
    expect(document.querySelector(".psx3-figs")).toBeNull();
    expect(document.querySelector(".fl-armeta b")!.textContent).toBe("12 pass · new list");
    expect([...document.querySelectorAll(".fl-arsum b")].length).toBe(3);
    cleanup();
    await openList("?preset=momentum-leaders");
    expect(await screen.findByRole("group", { name: "List as on" })).toBeTruthy();
    expect(document.querySelector(".psx3-figs")).not.toBeNull();       // the other lists keep them
  });
  it("the options box on a phone may shrink, so a long sub-theme line scrolls inside it", () => {
    const css = readFileSync(join(process.cwd(), "src/styles/adv659.css"), "utf8");
    expect(css).toMatch(/\.psx-screen \.psx3-strip > \.psx-opts \{ min-width: 0; max-width: 100%; \}/);
    expect(css).toMatch(/\.psx-screen h2 \.fl-hnew \{[^}]*white-space: nowrap/);      // NEW on one line beside a long name at 390 px
  });
});

describe("F30: no floating + button on the screener", () => {
  it("the phone tools button stays off the Advanced stock screener", () => {
    expect(NO_TOOLS_BUTTON.test("/advanced-score-screener")).toBe(true);
    expect(NO_TOOLS_BUTTON.test("/advanced-score-screener/x")).toBe(true);
    expect(NO_TOOLS_BUTTON.test("/stocks/TCS")).toBe(false);
  });
});

describe("SPEC 4: an All-rounders screen", () => {
  it("heading with NEW and its i (card text, the three parts, how it works); 'NN pass · new list' with its i; the summary strip; no Columns; Expand; the footer", async () => {
    await openList("?preset=combined-quality-momentum");
    const h2 = document.querySelector<HTMLElement>(".psx-tt h2")!;
    expect(h2.querySelector(".fl-hnew")!.textContent).toBe("NEW");
    fireEvent.click(within(h2).getByRole("button", { name: "About Quality momentum" }));
    const note = h2.querySelector<HTMLElement>("[role=note]")!;
    for (const t of ["Card text", "Fundamentals", "Against the market", "The chart", "How this screen works"]) expect(note.textContent).toContain(t);
    expect(document.querySelector(".fl-armeta b")!.textContent).toBe("12 pass · new list");
    fireEvent.click(screen.getByRole("button", { name: "About New list" }));
    expect(screen.getAllByRole("note").some((n) => n.textContent === AR_LIST_INFO)).toBe(true);
    expect(document.querySelector(".fl-arsum")!.textContent).toMatch(/^\d+ rated Healthy or Strong · \d+ lead their peers · \d+ industries$/);
    expect(document.querySelector(".fl-arsum")!.textContent).toBe("8 rated Healthy or Strong · 6 lead their peers · 4 industries");
    expect(screen.queryByRole("button", { name: /^Columns/ })).toBeNull();
    expect(screen.getByRole("button", { name: /^Expand$/ })).toBeTruthy();
    expect(screen.getByText(AR_FOOTER)).toBeTruthy();
    expect(document.querySelector(".psx-disc")!.textContent).toBe("A screen narrows a list. It is not a recommendation.");   // the disclaimer stays
  });
  it("the table: Close, Prism Fundamental, then Fundamentals, 6 months, From high, Setup or pattern, On how many, Industry", async () => {
    await openList("?preset=combined-quality-momentum");
    expect(heads().slice(2)).toEqual(["Close (₹)", "Prism Fundamental", "Fundamentals", "6 months", "From high", "Setup or pattern", "On how many", "Industry"]);
    expect(document.querySelector(".fl-fold")).toBeNull();
    const r1 = table().tBodies[0].rows[1], at = (h: string) => r1.cells[heads().indexOf(h)].textContent;
    expect(at("Fundamentals")).toBe("Quality 61 · Growth 71");
    expect(at("From high")).toBe("1.0% below");
    expect(at("Setup or pattern")).toBe("Daily base · +1 more");
    expect(at("On how many")).toBe("2 of 4Screens 1 · 3");
    const r0 = table().tBodies[0].rows[0];
    expect(r0.cells[heads().indexOf("From high")].textContent).toBe("At the high");
    expect(r0.cells[heads().indexOf("Setup or pattern")].textContent).toBe(MINUS);
  });
  it("phone cards: the first ten, then 'Show all NN'", async () => {
    await openList("?preset=combined-quality-momentum");
    const cards = document.querySelector(".fl-arcards")!;
    expect(cards.querySelectorAll(".fl-arcard")).toHaveLength(10);
    expect(cards.querySelector(".fl-arcard")!.textContent).toContain("Large cap · Industry 0");
    fireEvent.click(within(cards as HTMLElement).getByRole("button", { name: "Show all 12" }));
    expect(cards.querySelectorAll(".fl-arcard")).toHaveLength(12);
  });
  it("the cell words", () => {
    expect(arFund({ symbol: "X", prism_risk: 80, prism_quality: 70, cls_sector: "Financial Services" } as PresetRow, "combined-low-risk-leaders")).toEqual(["Risk 80 · Quality 70", "Debt to equity not used (financial)"]);
    expect(arFund({ symbol: "X", prism_fundamental: 72 } as PresetRow, "combined-strong-results-setup")).toEqual(["Growth 72", "Strong results list"]);
    expect([fromHighText(0), fromHighText(-4.25), fromHighText(null)]).toEqual(["At the high", "4.3% below", null]);
    expect([setupsText(["VCP"]), setupsText(["VCP", "Flag", "Daily base"]), setupsText([])]).toEqual(["VCP", "VCP · +2 more", null]);
    expect(onText([1, 3])).toEqual(["2 of 4", "Screens 1 · 3"]);
  });
});

describe("The pack's own words only", () => {
  it("no 'Prototype' bar and no advice words on an All-rounders page", async () => {
    await openList("?preset=combined-quality-momentum");
    expect(document.body.textContent).not.toMatch(/Prototype/);
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|target|entry|exit|stop-loss)\b/i);
  });
});
