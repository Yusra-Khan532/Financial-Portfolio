// @vitest-environment jsdom
// Task #504 (developer file 45): an open ready-made screen. S13 the rank in List + chart and on the chart cards, S14 the header ("List as on" under the
// title, the latest list's pill hidden, Top gainers' words), S15 the table (header groups of 3 and 3, Sideways neutral, no "−0").
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("lightweight-charts", () => ({ createChart: () => ({ addSeries: () => ({ setData: () => undefined, createPriceLine: () => undefined }), timeScale: () => ({ fitContent: () => undefined }), remove: () => undefined, applyOptions: () => undefined }),
  CandlestickSeries: {}, LineSeries: {}, ColorType: { Solid: "solid" }, LineStyle: { Dashed: 2 } }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { ListChart } from "./ListChart";
import { ChartCards } from "../ChartCards";
import { ScorePill, TechPill } from "./ScreenView";
import { DateBar } from "./ScreenParts";
import { PresetPage } from "./PresetPage";
import { usePresetRoute } from "./usePresetRoute";
import { saveScreenView, type HistorySession, type PresetRow } from "../../../lib/presets";

const wrap = (ui: ReactNode) => render(<MemoryRouter>{ui}</MemoryRouter>);
const mk = (n: number, top = 0): PresetRow[] => Array.from({ length: n }, (_, i) => ({ symbol: `S${i + 1}`, name: `Company ${i + 1}`, price: 100 + i, ret_1d: 1, ...(i < top ? { top: true } : {}) }) as PresetRow);
const ranks = () => [...document.querySelectorAll(".psx-lc-list li")].map((li) => li.querySelector(".psx-lc-r")!.textContent);
afterEach(cleanup);

describe("S13: the rank in List + chart", () => {
  it("every row starts with its rank, read as 'Rank N'; page 2 starts at 26", () => {
    wrap(<ListChart rows={mk(3)} pick={null} onPick={() => undefined} toPanel={(r) => ({ symbol: r.symbol })} figure={null} first={25} count={60} />);
    expect(ranks()).toEqual(["Rank 26", "Rank 27", "Rank 28"]);
    expect([...document.querySelectorAll(".psx-lc-list li")].every((li) => li.firstElementChild!.classList.contains("psx-lc-r"))).toBe(true);
    expect(screen.getAllByRole("option")[0].textContent!.startsWith("Rank 26")).toBe(true);
  });
  it("a Top 10 screen: the gold rank badge (no crown, task #542 R3) on rows 1-10 only, and the line on row 11 only", () => {
    wrap(<ListChart rows={mk(13, 10)} pick={null} onPick={() => undefined} toPanel={(r) => ({ symbol: r.symbol })} figure={null} count={34} topCount={10} />);
    const lis = [...document.querySelectorAll(".psx-lc-list li")];
    expect(lis.map((li) => !!li.querySelector(".psx-lc-r .psx-gold"))).toEqual([...Array(10).fill(true), false, false, false]);
    expect(document.querySelector(".rms-shine")).toBeNull();
    expect(lis.slice(0, 10).every((li) => li.classList.contains("is-top"))).toBe(true);
    expect(lis.map((li) => li.classList.contains("psx-lc-rest"))).toEqual([...Array(10).fill(false), true, false, false]);
    expect(lis[10].getAttribute("data-sep")).toBe("Top 10 above · The other 24 that pass");
    expect(lis.filter((li) => li.hasAttribute("data-sep"))).toHaveLength(1);
    expect(ranks()[9]).toBe("Rank 10");   // task #542 R3: no crown, so no stray space before the number
  });
  it("other screens: plain numbers, no badge, no line", () => {
    wrap(<ListChart rows={mk(12)} pick={null} onPick={() => undefined} toPanel={(r) => ({ symbol: r.symbol })} figure={null} count={12} />);
    expect(document.querySelector(".psx-gold")).toBeNull();
    expect(document.querySelector(".psx-lc-rest, [data-sep]")).toBeNull();
    expect(ranks()[11]).toBe("Rank 12");
  });
});

describe("S13: the rank on the chart cards", () => {
  it("the same rank before the logo, and ', rank N' in the card's name", () => {
    const rows = [{ symbol: "AAA", name: "Alpha Ltd", rank: 1, top: true }, { symbol: "BBB", name: "Beta Ltd", rank: 11 }];
    const { container } = wrap(<ChartCards rows={rows as never} loading={false} series={{}} onOpen={() => undefined} />);
    const cards = [...container.querySelectorAll(".cc-card")];
    expect(cards.map((c) => c.getAttribute("aria-label"))).toEqual(["Open the Alpha Ltd chart, rank 1", "Open the Beta Ltd chart, rank 11"]);
    expect(cards.map((c) => c.querySelector(".cc-h")!.firstElementChild!.className)).toEqual(["psx-lc-r", "psx-lc-r"]);
    expect(cards.map((c) => !!c.querySelector(".cc-h > .psx-lc-r .psx-gold"))).toEqual([true, false]);
    expect(container.querySelector(".rms-shine")).toBeNull();
  });
});

describe("S15 (i) and S4: technical views in the screen table", () => {
  it("Sideways takes the neutral class, and -0.3 reads 0 (no '−0')", () => {
    const { container } = render(<><TechPill v={-0.3} /><TechPill v={5} /><TechPill v={44} /><TechPill v={-31} /><ScorePill v={-0.3} signed /></>);
    const pills = [...container.querySelectorAll(".psx3-tp")];
    expect(pills.map((p) => p.className)).toEqual(["psx3-tp flat", "psx3-tp flat", "psx3-tp hi", "psx3-tp lo"]);
    expect(pills.map((p) => p.querySelector(".psx3-tpn")!.textContent)).toEqual(["► 0", "► +5", "▲ +44", "▼ −31"]);
    expect(container.querySelector(".sc")!.textContent).toBe("0");
    expect(container.querySelector(".sc")!.className).toBe("sc flat");
    expect(container.textContent).not.toMatch(/[−-]0(?![\d.,])/);
  });
});

const SESSIONS: HistorySession[] = [{ date: "2026-12-02", count: 34, rulesUpdated: false, status: "latest", saved: true }, { date: "2026-12-01", count: 33, rulesUpdated: false, status: "saved", saved: true }] as HistorySession[];
const LIST2 = { date: "2026-12-02", latest: "2026-12-02", count: 34, joined: 1, left: 0, prev: "2026-12-01", first: "2026-11-13", rulesUpdated: false };

describe("S14: 'List as on' under the title", () => {
  it("the latest list: one line with the eyebrow first, the pill not marked past (CSS hides it, the date button carries the dot)", () => {
    const { container } = render(<DateBar sessions={SESSIONS} asOn={null} setAsOn={() => undefined} list={LIST2} eyebrow={<span className="psx-eyebrow">Advanced · Top rated</span>} />);
    const bar = container.querySelector(".psx3-date")!;
    expect(bar.className).toBe("psx3-date psx3-meta");
    expect(bar.firstElementChild!.textContent).toBe("Advanced · Top rated");
    expect(bar.querySelector(".psx3-pill")!.classList.contains("is-past")).toBe(false);
    expect(bar.querySelector(".psx3-figs")!.textContent).toBe("34 companies · +1 joined · 0 left since 1 Dec i");   // task #659 (faults 28, 68): the i keeps to the last word, inside the line
    expect(bar.querySelector(".psx3-sum")).toBeNull();                    // the facts moved to the strip
  });
  it("an older list keeps its gold pill", () => {
    const { container } = render(<DateBar sessions={SESSIONS} asOn="2026-12-01" setAsOn={() => undefined} list={{ ...LIST2, date: "2026-12-01", count: 33, prev: null }} eyebrow={<span className="psx-eyebrow">Advanced · Top rated</span>} />);
    expect(container.querySelector(".psx3-date")!.className).toBe("psx3-date psx3-meta is-past");
    expect(container.querySelector(".psx3-pill")!.className).toBe("psx3-pill is-past");
    expect(container.querySelector(".psx3-pill")!.textContent).toBe("Past list · As it stood after the 1 Dec close");
  });
});

// ---------- the open screen, mounted ----------
const P = (id: string, name: string, o = {}) => ({ id, name, group: "Top rated", cardText: name + " text", count: 34, asOf: "2026-12-02", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false, ...o });
const LIST = { asOf: "2026-12-02", groups: [{ id: "top-rated", name: "Top rated", presets: [P("hr", "Highest-rated large caps", { top10: true }), P("gainers-day", "Top gainers today", { kind: "gainers" })] }] };
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const ROWS = Array.from({ length: 12 }, (_, i) => ({ symbol: `S${i + 1}`, name: `Company ${i + 1}`, rank: i + 1, price: 100 + i, ret_1d: 0.5, market_cap: 50000 + i, prism_final: 90 - i, prism_st_score: i === 11 ? -0.3 : i === 10 ? 5 : 40, badges: [], ...(i < 10 ? { top: true } : {}) }));
const HR = { id: "hr", name: "Highest-rated large caps", asOf: "2026-12-02", count: 34, shown: 12, topCount: 10, listText: "Top 10 of 34 that pass", cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: ["Rule one"],
  columns: [col("price", "LTP", "num2", "Price"), col("market_cap", "Market cap", "cr", "Price"), col("prism_final", "Prism score", "score", "FinLit Prism"), col("prism_st_score", "Short-term view", "score", "FinLit Prism")],
  rows: ROWS, chips: [], list: LIST2, summary: { count: 34, held: 33, up: 21, down: 13, nearHigh: 18, highHeld: 9, sound: 34 } };
const GAIN = { id: "gainers-day", name: "Top gainers today", asOf: "2026-12-02", count: 2, shown: 2, cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: [], chips: [], list: null,
  heading: "The 2 biggest rises among companies that joined an Advanced screen before 2 Dec.",
  columns: [{ key: "joined", label: "Joined", format: "text", align: "left" }, { key: "screen", label: "Screen it came from", format: "text", align: "left" }, { key: "since", label: "Since it joined", format: "pct", align: "right" }],
  rows: [{ symbol: "AAA", name: "Alpha", rank: 1, joined: "2026-12-01", screen: "Highest-rated mid caps", since: 9.1, badges: [] }, { symbol: "BBB", name: "Beta", rank: 2, joined: "2026-11-28", screen: "Momentum", since: 4.2, badges: [] }] };

beforeEach(() => {
  saveScreenView("table");
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    if (/\/history/.test(u)) return ok({ sessions: SESSIONS });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-13" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    if (/\/presets\/hr/.test(u)) return ok(HR);
    if (/\/presets\/gainers-day/.test(u)) return ok(GAIN);
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({ rows: [] });
  }));
});
const Page = () => { const r = usePresetRoute(); return <PresetPage route={r} basics={<span>basics</span>} />; };
const mount = (qs: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page /></MemoryRouter></QueryClientProvider>);

describe("S14 and S15 on an open screen", () => {
  it("the header: 'List as on' under the title, the facts in one strip; the table's groups span 3 and 3 and the gold rank is on rows 1-10", async () => {
    mount("?preset=hr");
    const table = await screen.findByRole("table");
    await screen.findByText("List as on");
    const tt = document.querySelector(".psx-top .psx-tt")!;
    expect(tt.querySelector("h2 + .psx3-date.psx3-meta")).toBeTruthy();
    expect(tt.querySelector(".psx3-meta > .psx-eyebrow")!.textContent).toBe("Advanced · Top rated");
    expect(document.querySelectorAll(".psx-eyebrow")).toHaveLength(1);
    // task #555 (A7): the "in brief" strip goes
    expect(document.querySelector(".psx3-sum")).toBeNull();
    const g = [...table.querySelectorAll("thead tr.psx3-g th")];
    // task #504 (S19): Company spans # (with the tick box) and Company; Market cap and the 3-month chart start off; no Report column.
    // Task #555 (A3): two heading rows; the groups have no date and an (i) each
    expect(g.map((th) => (th as HTMLTableCellElement).colSpan)).toEqual([2, 1, 2]);
    expect(table.querySelector("thead tr.psx3-k")).toBeNull(); expect(table.querySelectorAll("thead tr")).toHaveLength(2);
    expect(g[1].querySelector(".psx3-gl")!.firstChild!.textContent).toBe("Price");
    expect(g[1].querySelector("button[aria-label='About Price']")).toBeTruthy();
    const body = [...table.querySelectorAll("tbody tr")];
    expect(body.map((tr) => !!tr.querySelector("td.psx-n .psx-gold"))).toEqual([...Array(10).fill(true), false, false]);
    expect(table.querySelector(".rms-shine")).toBeNull();   // task #542 R3
    expect(within(body[11] as HTMLElement).queryByText(/[−-]0$/)).toBeNull();
    // task #555 (A6): the trend's label only; the reading (rounded, no "−0") in the tooltip
    expect(body[11].querySelector(".fl-tl")!.className).toBe("fl-tl flat");
    expect(body[11].querySelector(".fl-tl")!.textContent).toBe("► Sideways");
    expect(body[11].querySelector("td.fl-trc")!.getAttribute("title")).toMatch(/\(reading 0 on a scale/);
    expect(body[10].querySelector(".fl-tl")!.className).toBe("fl-tl flat");
  });
  it("Top gainers: '2 companies · As of the 2 Dec close', the plain note, Joined as '1 Dec', and no 'as they stood' line", async () => {
    mount("?preset=gainers-day");
    const table = await screen.findByRole("table");
    const meta = document.querySelector(".psx-meta")!;
    expect(meta.querySelector("b")!.textContent).toBe("2 companies");
    expect(meta.textContent).toContain("as of the 2 Dec close");
    expect(screen.getByText("The 2 biggest rises among companies that joined an Advanced screen before 2 Dec.")).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/as they stood/);
    // task #659 (C13, F25): the gain sits right after the name, then Came from, Joined ("1 Dec") and Still on it
    const heads = [...(table as HTMLTableElement).tHead!.rows[(table as HTMLTableElement).tHead!.rows.length - 1].cells].map((th) => (th.querySelector("button")?.textContent ?? th.textContent!).replace(/[↕▲▼]/g, "").trim());
    expect(heads).toContain("Joined");
    const joined = [...table.querySelectorAll("tbody tr")].map((tr) => tr.querySelectorAll("td")[heads.indexOf("Joined")].textContent);
    expect(joined).toEqual(["1 Dec", "28 Nov"]);
    expect([...table.querySelectorAll("tbody tr")][0].querySelectorAll("td")[2].textContent).toMatch(/^\+9\.1%/);
  });
});
