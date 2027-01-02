// @vitest-environment jsdom
// Task #659, phases 6 and 7 (the 17 Dec check of the Advanced stock screener, the 18 Dec recheck N1-N17 and the 3 points of 17 Dec). Each describe
// names its fault numbers; every test here fails on the page before this phase (fix/659-layout at 18390ee).
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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
import { CellValue, ListCards, ScorePill, asOfText, cameFrom, leftOn, matchText, lastFilled, SIDE_HINT, NO_DAY, codeText, GROUP_TIP } from "./ScreenView";
import { FilterChips, DateBar } from "./ScreenParts";
import { arSummary, keySpec, setupsText } from "./listKey";
import { Card } from "./ScreensStrip";
import { groupHint } from "../../../p1/track/GroupLine";
import { LockedPresets } from "./LockedPresets";
import { INFO_BAND_SECTOR } from "./PsxInfo";
import { ddn, sameReason, shownGap } from "../../../p1/track/data";
import { NO_BAR, sortPresetRows, type Preset, type PresetGroup, type PresetDetail } from "../../../lib/presets";
import { LOADING_LIST } from "./LoadingRows";
import { withTrendDate } from "./PresetPage";
import { MINUS } from "../../../lib/format";
import { resetScreenColsCache } from "../../../lib/screenCols";
import { p1, prismWord1, signed1, cname, unitOf, withUnit, lowBase, oneTerm, sectorName, industryOf, LOW_BASE_WORDS } from "../../../lib/screener659p7";
import type { PresetRow } from "../../../lib/presets";
import { shortDay } from "../ChartCards";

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
const text = (n: ReactNode) => { const { container } = render(<>{n}</>); const t = ((container.firstElementChild as HTMLElement | null)?.innerText ?? [...container.querySelectorAll("*")].filter((e) => !e.children.length).map((e) => e.textContent).join(" ")).replace(/\s+/g, " ").trim(); cleanup(); return t; };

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
    expect(screen.queryByText(/Unlock with Gold|Notify me/)).toBeNull();
  });
});

// ---------------------------------------------------------------------------------------------------------------------------- phase 7: the page faults
const table = async (qs = "?preset=highest-rated-large") => { mount(qs); return await waitFor(() => { const t = document.querySelector("table.psx3-t tbody tr"); expect(t).toBeTruthy(); return t!; }); };

describe("faults 11, N1, P3: Prism to one decimal everywhere on the screener, the band word from the shown number", () => {
  it("the badge reads 64.7 Average for 64.69 and 79.6 Healthy for 79.6 (it read 65 / 80)", () => {
    expect(text(<ScorePill v={64.69} k="prism_final" />)).toBe("64.7 Average");
    expect(text(<ScorePill v={79.6} k="prism_final" />)).toBe("79.6 Healthy");
    expect(p1(79.96)).toBe("80.0"); expect(prismWord1(79.96)).toBe("Strong"); expect(prismWord1(64.69)).toBe("Average");
  });
  it("Rating downgrades' second line takes the word from the shown score, never '80 Healthy'", () => {
    const k = keySpec({ id: "rating-downgrades", columns: [col("prism_change", "Prism change", "num1", "On this list")] } as unknown as PresetDetail, null, () => null)!;
    expect(k.line2!({ symbol: "543542", prism_before: 79.96, prism_before_rating: "Healthy", prism_before_day: "2026-11-17" } as unknown as PresetRow)).toBe("From 80.0 Strong on 17 Nov");
  });
  it("the All-rounders strip counts by the shown word: ACUTAAS 64.69 and PHOENIXLTD 64.75 are Average", () => {
    expect(arSummary([{ symbol: "ACUTAAS", prism_final: 64.69 }, { symbol: "PHOENIXLTD", prism_final: 64.75 }, { symbol: "X", prism_final: 65.0 }] as PresetRow[]).sound).toBe(1);
  });
  it("the table's Prism column shows one decimal and its word", async () => {
    ROWS = [row(0, { prism_final: 64.69 })];
    await table();
    expect(document.querySelector("table.psx3-t tbody")!.textContent).toMatch(/64\.7\s*Average/);
  });
});

describe("fault 12: Company sorts by the name shown", () => {
  it("A to Z by name, not by code", () => {
    const xs = sortPresetRows([{ symbol: "ZED", name: "ALPHA LTD" }, { symbol: "ABC", name: "Zeta Ltd" }] as PresetRow[], { key: "symbol", dir: 1 });
    expect(xs.map((r) => r.symbol)).toEqual(["ZED", "ABC"]);
  });
});

describe("fault 13, A3: Top gainers mark a leaver 'Left on …'; leavers show a dash, not a blank", () => {
  it("reads leftOn, then gainTo when stopped, then the old Still on words", () => {
    expect(leftOn({ symbol: "A", leftOn: "2026-12-16" } as PresetRow)).toBe("Left on 16 Dec");
    expect(leftOn({ symbol: "A", stopped: true, gainTo: "2026-12-15" } as PresetRow)).toBe("Left on 15 Dec");
    expect(leftOn({ symbol: "A", stillOn: "Left 2026-12-12" } as PresetRow)).toBe("Left on 12 Dec");
    expect(leftOn({ symbol: "A", stillOn: "On the list" } as PresetRow)).toBeNull();
  });
  it("QUICKHEAL with no saved join day reads — in Left the list", async () => {
    await table();
    const cell = await waitFor(() => { const td = [...document.querySelectorAll(".psx3-lt tbody tr")].find((t) => /QUICKHEAL/.test(t.textContent ?? "")); expect(td).toBeTruthy(); return td!; });
    expect(cell.querySelectorAll("td")[1].textContent).toBe(MINUS);
  });
});

describe("fault 14: profit growth from a very low base is said and placed last", () => {
  it("marks it and puts it after the normal figures", async () => {
    COLS = [...BASE, col("q_profit_yoy", "Profit growth (%)", "pct", "Results")];
    ROWS = [row(0, { q_profit_yoy: 21180.3 }), row(1, { q_profit_yoy: 40 })];
    await table();
    expect(lowBase(21180.3)).toBe(true);
    expect(await screen.findByText(LOW_BASE_WORDS)).toBeTruthy();
    const names = [...document.querySelectorAll("table.psx3-t tbody td.psx3-co b")].map((b) => b.textContent);
    expect(names).toEqual(["Company 1", "Company 0"]);
  });
});

describe("faults 17, 24, 71, P2: the name first without Ltd, size and code under it, Provisional once", () => {
  it("Company 1, then 'Mid cap · S1'", async () => {
    await table();
    const td = document.querySelector("table.psx3-t tbody tr:nth-child(2) td.psx3-co")!;
    expect(td.querySelector("b")!.textContent).toBe("Company 1");
    expect(td.querySelector(".psx-cn > small")!.textContent).toBe("Mid cap · S1");
    expect(cname("TATA CONSULTANCY SERVICES LIMITED")).not.toMatch(/Limited$/i);
    expect(codeText({ symbol: "526433" } as PresetRow)).toBe("BSE 526433");
  });
});

describe("faults 18, 19, 21, 29: the page scrolls; a sideways hint; short headings; one Expand", () => {
  it("one Expand button, no '4 pillars' link in the header, the hint words", async () => {
    await table();
    expect(screen.getAllByRole("button", { name: /Expand/ })).toHaveLength(1);
    expect(screen.queryByText(/from the 4 pillars/)).toBeNull();
    expect(SIDE_HINT).toBe("Scroll sideways for more columns");
    expect(document.querySelector(".tw-tall")).toBeNull();
  });
});

describe("fault 20: own figures carry units", () => {
  it("%, × and whole sessions", () => {
    expect(withUnit(53.2, unitOf("Promoter stake (%)"))).toBe("53.2%");
    expect(withUnit(1.84, unitOf("Volume against its 50-day average"))).toBe("1.8×");
    expect(withUnit(7.6, unitOf("Sessions in the range"))).toBe("8");
    expect(render(<CellValue v={53.2} f="num1" k="promoter_stake" u="pct" />).container.textContent).toBe("53.2%");
  });
});

describe("faults 22, 70: Since added is the gain and the day; 'Added today'; NIFTY 500 on hover", () => {
  it("a company added at this close reads Added today", async () => {
    ROWS = [row(0, { added_on: "2026-12-16", since_added_pct: 0 }), row(1)];
    await table();
    expect(document.querySelector("table.psx3-t tbody")!.textContent).toMatch(/Added today/);
    expect(screen.queryByText(/NIFTY 500 \+0\.4%/)).toBeNull();
  });
});

describe("faults 25, N7: no −0.0; a missing day change says why", () => {
  it("signed1", () => { expect(signed1(-0.01)).toBe("0.0"); expect(signed1(0.04)).toBe("0.0"); expect(signed1(-1.26)).toBe(MINUS + "1.3"); expect(NO_DAY).toMatch(/^No day change/); });
});

describe("faults 27, N17: the group line names the open list", () => {
  it("'has 3 lists · showing Pullback.'", () => { expect(groupHint(3, "Pullback")).toBe("has 3 lists · showing Pullback."); expect(groupHint(3, null)).not.toMatch(/first is open/); });
  it("on the page", async () => {
    await table();
    expect(await screen.findByText(/has 3 lists · showing Highest-rated large caps\./)).toBeTruthy();
  });
});

describe("faults 28, 68: the (i) keeps its last word", () => {
  it("'left since 15 Dec' and its i in one unbreakable span", async () => {
    await table();
    const nw = await waitFor(() => { const x = document.querySelector(".psx3-figs .pz-nw"); expect(x).toBeTruthy(); return x!; });
    expect(nw.textContent).toMatch(/^15 Dec/);
    expect(nw.querySelector("button")).toBeTruthy();
  });
});

describe("faults 30, 35, P1: no switched-off Save screen; Clear screen in words; New beside the title", () => {
  it("Clear screen without a lone ✕; no Save screen", async () => {
    await table();
    expect(screen.getByRole("button", { name: "Clear screen" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save screen" })).toBeNull();
  });
});

describe("faults 31, 33, 34, N10, N14: the strip", () => {
  const g = { id: "combined", name: "All-rounders", presets: [] } as unknown as PresetGroup;
  it("no card is numbered; New in sentence case; None tonight said once", () => {
    const p = { ...P("quality-momentum", "Quality momentum", "combined"), number: 1, isNew: true, count: 0 } as unknown as Preset;
    render(<Card p={p} group={g} on={false} planName="Gold" onPick={() => undefined} />);
    expect(screen.getByRole("button").querySelector(".rms-t")!.textContent).toBe("Quality momentumNew");
    expect(screen.getAllByText("None tonight")).toHaveLength(1);
  });
  it("the group buttons have no icons and no gold frame", async () => {
    await table();
    const tabs = await screen.findAllByRole("tab");
    expect(tabs.some((t) => t.querySelector("svg") || t.classList.contains("is-feat"))).toBe(false);
  });
});

describe("faults 32, N3: one header form; the header counts what passes the filters", () => {
  it("as of the 16 Dec close; 29 of 177 match", () => {
    expect(asOfText("2026-12-16")).toBe("as of the 16 Dec close");
    expect(matchText({ count: 177, available: 29 })).toBe("29 of 177 match");
  });
  it("the date bar shows it in place of the count", () => {
    render(<MemoryRouter><DateBar sessions={[{ date: "2026-12-16", status: "latest", saved: true, count: 177, rulesUpdated: false }]} asOn={null} setAsOn={() => undefined} list={null} match="29 of 177 match" /></MemoryRouter>);
    expect(screen.getByText("29 of 177 match")).toBeTruthy();
  });
});

describe("faults 38, N8, N13: filters once; ₹ ranges; search in the full table", () => {
  it("with a filter on, the chip row keeps only Clear all", () => {
    render(<FilterChips f={{ bar: { ...NO_BAR, sizes: ["Large"] }, set: () => undefined }} once />);
    expect(screen.queryByText("Large cap")).toBeNull();
    expect(screen.getByRole("button", { name: "Clear all" })).toBeTruthy();
  });
  it("the market cap options say their ₹ ranges; Expand has a search box", async () => {
    await table();
    fireEvent.click(screen.getByRole("button", { name: /^Market cap/ }));
    expect(await screen.findByText("Above ₹75,000 Cr")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Expand/ }));
    expect(await screen.findByRole("searchbox", { name: "Search the full table" })).toBeTruthy();
  });
});

describe("faults 42, 44, N5, N9, 61: names and words", () => {
  it("one industry name; chart dates; one source; commas; one term", () => {
    expect(industryOf({ cls_industry: "Exchange and data platform", sector: "Capital Markets" })).toBe("Exchange and data platform");
    expect(shortDay("2026-12-16")).toBe("16 Dec");
    expect(cameFrom("Breakout (also Pullback, Shakeout)")).toEqual(["Breakout", ["Pullback", "Shakeout"]]);
    expect(sectorName("Oil Gas & Consumable Fuels")).toBe("Oil, Gas & Consumable Fuels");
    expect(oneTerm("Nifty 500 and Growth & Profitability")).toBe("NIFTY 500 and Growth");
  });
});

describe("faults 45, 46, 48, N2, N11: Track record and Changes", () => {
  it("the gap from the shown figures; one reason; no lone month", () => {
    expect(shownGap(1.46, 0.94)).toBeCloseTo(0.6, 5);
    expect(sameReason("its Prism rating weakened")).toBe("its Prism Fundamental weakened");
    expect(ddn("2026-11-16")).toBe("16\u00a0Nov");
    expect(readFileSync(join(process.cwd(), "src/p1/track/TrackViews.tsx"), "utf8")).toMatch(/rec\.points\.filter\(\(p\) => p\.date <= s\.to!\)/);
    expect(readFileSync(join(process.cwd(), "src/p1/track/TrackViews.tsx"), "utf8")).not.toMatch(/more left/);
  });
});

describe("faults 49, 50, 60: themes count, an empty list, closest misses", () => {
  it("an empty list says when it last had companies, has no filters, and no misses that are not close", async () => {
    ROWS = []; EXTRA = { closestMisses: [{ symbol: "RELIANCE", name: "Reliance", failed: ["a", "b"] }] };
    await waitFor(async () => { mount("?preset=highest-rated-large"); expect(await screen.findByText(/It last had companies after the 15 Dec close/)).toBeTruthy(); });
    expect(screen.queryByText(/closest to qualifying/)).toBeNull();
    expect(screen.queryByRole("searchbox", { name: "Search this screen" })).toBeNull();
    expect(lastFilled({ date: "2026-12-15", count: 11, rulesUpdated: false })).toBe("It last had companies after the 15 Dec close (11).");
  });
});

describe("fault 51: every item, never '+N more'", () => {
  it("setups list all", () => { expect(setupsText(["Breakout", "Pullback", "Shakeout"])).toBe("Breakout · Pullback · Shakeout"); });
});

describe("fault 53: the sector run is daily", () => {
  it("says so", () => { expect(INFO_BAND_SECTOR).toMatch(/daily since 5 Dec/); expect(GROUP_TIP.sector).toMatch(/daily since 5 Dec/); });
});

describe("faults 62, 64, N4: phone cards for every list; one Filters button", () => {
  it("cards with code, size, Close / Day / Since added and the two trends", async () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q === "(max-width: 640px)", media: q, addEventListener: () => undefined, removeEventListener: () => undefined }));
    await table();
    const cards = document.querySelectorAll(".fl-lcards li");
    expect(cards.length).toBe(12);
    expect(cards[0].textContent).toMatch(/S0 · Mid cap/);
    expect(cards[0].textContent).toMatch(/Short term: .* · Long term: /);
    expect(screen.getByRole("button", { name: "Filters" })).toBeTruthy();
    render(<MemoryRouter><ListCards rows={[row(5)]} first={0} listDay="2026-12-16" /></MemoryRouter>);
  });
});

describe("N16: signed out, one name and one Unlock", () => {
  it("Ready-made screens, no second Unlock", async () => {
    render(<QueryClientProvider client={client()}><LockedPresets /></QueryClientProvider>);
    expect((await screen.findByRole("heading", { level: 2 })).textContent).toMatch(/^Ready-made screens/);
    expect(screen.queryByRole("button", { name: /Unlock with Gold|Notify me/ })).toBeNull();
  });
});

describe("faults 23, 26, 35, 36, 63, 66, 67, 09-4: the screener's CSS", () => {
  it("sentence case, readable arrows, one-width trends, touch areas, the phone row", () => {
    const c = css("screener659p7.css");
    expect(c).toMatch(/text-transform:none!important;letter-spacing:0!important/);
    expect(c).toMatch(/th \.psx3-ar\{opacity:1!important;color:var\(--muted\)!important\}/);
    expect(c).toMatch(/td\.fl-trc > \*\{min-width:138px/);
    expect(c).toMatch(/width:40px;height:40px/);
    expect(c).toMatch(/\.fl-perrow\{display:none!important\}/);
    expect(c).toMatch(/\.psx3-seg2\{flex:1 1 auto!important;min-width:0;flex-wrap:nowrap!important;overflow-x:auto/);
    expect(c).toMatch(/\.sx-root \.psx-themes\{display:grid!important;grid-template-columns:repeat\(var\(--fl-cols,3\)/);
  });
});

describe("29 Dec, fault 8: the trend scores' day beside the price day when it is behind", () => {
  it("names it when older, and adds nothing when it is the same day or not known", async () => {
    const line = "Prism scores 28 Dec 2026 · Prices of the 28 Dec close";
    expect(withTrendDate(line, "2026-12-23", "2026-12-28")).toBe(line + " · Trend scores 23 Dec 2026");
    expect(withTrendDate(line, "2026-12-28", "2026-12-28")).toBe(line);
    expect(withTrendDate(line, null, "2026-12-28")).toBe(line);
    expect(withTrendDate(null, "2026-12-23", "2026-12-28")).toBe("Trend scores 23 Dec 2026");
    LIST = { ...LIST, trendAsOf: "2026-12-11" };
    await table();
    await waitFor(() => expect(document.querySelector(".xsh-date")?.textContent).toContain("Trend scores 11 Dec 2026"));
  });
});
