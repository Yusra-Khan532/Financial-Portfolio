// @vitest-environment jsdom
// Task #660, part O (the Advanced stock screener rows of the 13 Dec UI/UX pack still open after #659). Each describe names its rows; every test here
// fails on the page before this part (main 140331f): the key columns, the i notes, the caption, the phone and landscape rules, the Charts per-row choice,
// the # cell on a touch screen and Columns › Any figure.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../ChartPanel", () => ({ ChartPanel: ({ row }: { row: { name?: string; symbol: string } }) => <aside data-testid="panel">{row.name || row.symbol}</aside> }));
vi.mock("../../CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../../../lib/ui", async (o) => ({ ...(await o<object>()), useThemeKey: () => "light", useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
import { PresetPage } from "./PresetPage";
import { usePresetRoute } from "./usePresetRoute";
import { KEY_HEADER, chgText, keySpec, riskWhy } from "./listKey";
import { COL_TIP, LT_TIP, PILLAR_TIP, ST_TIP, listColumns } from "./ScreenView";
import { INFO } from "./PsxInfo";
import { FigurePicker } from "./FigurePicker";
import { detailPath, type PresetColumn, type PresetRow } from "../../../lib/presets";
import { COLS_START, FIG_MAX, resetScreenColsCache, screenColsOf, setScreenCols, toggleFig } from "../../../lib/screenCols";
import { MINUS } from "../../../lib/format";

const css = (f: string) => readFileSync(join(process.cwd(), "src/styles", f), "utf8");
const P = (id: string, name: string, group: string) => ({ id, name, group, cardText: name + " text", count: 12, asOf: "2026-12-16", status: "live", blockedReason: null, chips: [], howItWorks: ["Rule one"], locked: false });
const LIST = { asOf: "2026-12-16", tab: "advanced", groups: [{ id: "trend", name: "Momentum", featured: true, presets: [P("momentum-leaders", "Momentum leaders", "trend")] }] };
const col = (key: string, label: string, format: string, band: string, align = "right") => ({ key, label, format, align, band });
const BASE = [col("rank", "#", "num0", "Company"), col("name", "Company", "text", "Company", "left"), col("price", "Close (₹)", "num2", "Price & size"), col("prism_final", "Prism", "score", "FinLit Prism"),
  col("prism_fundamental", "Growth & Profitability", "score", "FinLit Prism"), col("prism_valuation", "Valuation", "score", "FinLit Prism"), col("prism_quality", "Quality", "score", "FinLit Prism"),
  col("prism_risk", "Risk", "score", "FinLit Prism"), col("prism_st_score", "Short term", "score", "Technical views"), col("prism_lt_score", "Long term", "score", "Technical views"),
  col("added_on", "Added", "date", "On this list", "left"), col("since_added_pct", "Since added", "since", "On this list")];
const row = (i: number): PresetRow => ({ symbol: `S${i}`, name: `Company ${i}`, rank: i + 1, price: 100 + i, prism_final: 70, prism_fundamental: 70, prism_valuation: 60, prism_quality: 60, prism_risk: 60,
  prism_st_score: 30, prism_lt_score: 30, added_on: "2026-12-01", since_added_pct: 2 } as PresetRow);
let calls: string[] = [];
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); resetScreenColsCache(); calls = [];
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    calls.push(u);
    const ok = (body: unknown) => ({ ok: true, status: 200, headers: new Headers(), json: async () => body }) as unknown as Response;
    const url = new URL(u, "http://x");
    if (/\/history/.test(u)) return ok({ sessions: [] });
    if (/\/left/.test(u)) return ok({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-13" });
    if (/\/prices/.test(u)) return ok({ range: "3M", series: {} });
    if (/\/api\/screener\/catalog/.test(u)) return ok({ groups: [{ id: "valuation", label: "Valuation", tier: "basic", metrics: [
      { key: "pe", label: "P/E", unit: "x", locked: false }, { key: "pb", label: "Price to book", unit: "x", locked: false }, { key: "ev_ebitda", label: "EV / EBITDA", unit: "x", locked: true }] },
      { id: "profitability", label: "Profitability", tier: "basic", metrics: [{ key: "roe", label: "ROE", unit: "%", locked: false }, { key: "roce", label: "ROCE", unit: "%", locked: false }] }] });
    const m = /\/api\/screener\/presets\/([a-z-]+)$/.exec(url.pathname);
    if (m) {
      const figs = (url.searchParams.get("fig") ?? "").split(",").filter(Boolean);
      const rows = Array.from({ length: 12 }, (_, i) => ({ ...row(i), ...Object.fromEntries(figs.map((k) => [k, 10 + i])) }));
      return ok({ id: m[1], name: "Momentum leaders", asOf: "2026-12-16", count: 12, shown: 12, cardText: "Card", disclaimer: "A screen narrows a list. It is not a recommendation.", howItWorks: ["Rule one"],
        columns: [...BASE, ...figs.map((k) => col(k, k.toUpperCase(), "num1", "Your figures"))], rows, chips: [], pageSize: 25, offset: 0, available: 12, hasMore: false,
        list: { date: "2026-12-16", latest: "2026-12-16", count: 12, joined: 0, left: 0, prev: "2026-12-15", first: "2026-11-11", rulesUpdated: false } });
    }
    if (/\/api\/screener\/presets/.test(u)) return ok(LIST);
    return ok({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
const Page = () => { const r = usePresetRoute(); return r.id ? <PresetPage route={r} /> : null; };
const mount = (qs: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + qs]}><Page /></MemoryRouter></QueryClientProvider>);

// ---------------------------------------------------------------------------------------------------------------------------- key columns
const OWN: PresetColumn = { key: "rank_score", label: "Rank score", format: "score", align: "right", band: "This screen" };
const spec = (id: string, cols: PresetColumn[] = [OWN]) => keySpec({ id, columns: cols, keyCol: undefined }, null, (r, c) => String(r[c.key] ?? ""))!;
const shown = (n: ReactNode) => { const { container } = render(<>{n}</>); const t = (container.textContent ?? "").replace(/\s+/g, " ").trim(); cleanup(); return t; };
const R = (o: Record<string, unknown>) => ({ symbol: "X", ...o }) as PresetRow;

describe("09-k1 … 09-k25, 09-s2: each screen's key column shows its own figure, with a second line where the row asks", () => {
  it("Rating upgrades and downgrades: the signed change and the score now ('+12 → 71', '−11 → 69'), the score a month ago below (09-k1, 09-k25)", () => {
    const up = spec("rating-upgrades");
    expect(up.header).toBe("Prism change");
    expect(shown(up.value(R({ prism_rise_30d: 12, prism_final: 71 })))).toBe("+12 → to 71.0");   // task #659 (faults 11, N1): Prism to one decimal
    const dn = spec("rating-downgrades");
    expect(shown(dn.value(R({ prism_change: -11, prism_final: 69.4 })))).toBe(`${MINUS}11 → to 69.4`);
    expect(dn.line2(R({ prism_before: 80, prism_before_rating: "Healthy", prism_before_day: "2026-11-17" }))).toBe("From 80.0 Strong on 17 Nov");   // the word from the shown figure, not the stored label
    expect([chgText(1.5), chgText(-0.02), chgText(12)]).toEqual(["+1.5", "0", "+12"]);
  });
  it("Near a 52-week high and Quality off its highs: how far below the high (09-k2, 09-k20)", () => {
    expect(spec("at-52-week-high").header).toBe("Below high");
    expect(shown(spec("at-52-week-high").value(R({ pct_from_high: 3.24 })))).toBe(`${MINUS}3.2%`);
    expect(shown(spec("quality-off-highs").value(R({ pct_from_high: 31 })))).toBe(`${MINUS}31.0%`);
    expect(spec("quality-off-highs").line2(R({ prism_quality: 81, prism_final: 70 }))).toBe("Quality 81 · Prism 70.0");
  });
  it("both trend views on the two 'Uptrend on both views' screens (09-k3, 09-k16)", () => {
    for (const id of ["both-views-positive", "bothtech"]) {
      const s = spec(id);
      expect(s.header).toBe("Short · Long");
      expect(shown(s.value(R({ prism_st_score: 41, prism_lt_score: 64 })))).toMatch(/Uptrend.*Strong uptrend/);
    }
  });
  it("Emerging tech names the sub-theme; the sector screens show rank, peer label and the list it is on (09-k6, 09-k8, 09-k10, 09-k11)", () => {
    expect(shown(spec("emerging-tech").value(R({ sub_theme: "EMS and electronics" })))).toBe("EMS and electronics");
    const lead = spec("sector-leaders-leading");
    expect(lead.header).toBe("Industry rank");
    expect(shown(lead.value(R({ sr_rank: 3, sr_ranked: 59 })))).toBe("3 of 59");
    expect(lead.line2(R({ sr_industry: "Cement & Cement Products" }))).toBe("Cement & Cement Products");
    expect(shown(spec("sector-early-leaders").value(R({ sr_peer: "Leader" })))).toBe("Leader");
    expect(shown(spec("sector-setups-behind").value(R({ sr_setups: "VCP · Flag" })))).toBe("VCP · Flag");
  });
  it("the Prism views and the value and risk screens key on the part they pick on (09-k13, 09-k14, 09-k15, 09-k21, 09-k24)", () => {
    expect([spec("strongsafe").key, spec("fairvalue").key, spec("weakvalue").key, spec("value-with-quality").key, spec("higher-risk-list").key])
      .toEqual(["prism_risk", "prism_fundamental", "prism_valuation", "prism_valuation", "prism_risk"]);
    expect(shown(spec("fairvalue").value(R({ prism_fundamental: 72.4, prism_valuation: 58 })))).toBe("72 · 58");
    expect(spec("value-with-quality").line2(R({ prism_quality: 66, prism_risk: 71 }))).toBe("Quality 66 · Safety index 71");
    expect(riskWhy(R({ prism_risk: 31, prism_final: 50, pct_from_high: 44, prism_lt_score: -60 }))).toBe("Low Safety index · 44% below its high, long-term downtrend");
    expect(spec("higher-risk-list").line2(R({ risk_why: "Low Prism Fundamental score" }))).toBe("Low Prism Fundamental score");
  });
  it("New RS high before price: the strength line's high and its strength rank, not 'Below high' (09-k17)", () => {
    const s = spec("pattern-rs_before_price", [{ key: "pf2", label: "Below high", format: "pctu", align: "right", band: "This screen" }]);
    expect(s.header).toBe("Strength line");
    expect(shown(s.value(R({ pf1: "New 52-week high" })))).toBe("New 52-week high");
    expect(s.line2(R({ pf4: 88 }))).toBe("Strength rank 88");
  });
  it("every blank says why; every header fits in 14 characters, has an i text of 300 characters or less and never advises", () => {
    const { container } = render(<>{spec("sector-leaders-leading").value(R({}))}</>);
    expect(container.querySelector(".psx-dash")!.getAttribute("title")).toMatch(/no rank/);
    cleanup();
    for (const [id, k] of Object.entries(KEY_HEADER)) {
      expect(k.header.length, id).toBeLessThanOrEqual(14);
      if (k.about) { expect(k.about.length, id).toBeLessThanOrEqual(300); expect(k.about, id).not.toMatch(/\b(buy|sell|hold|target|best)\b/i); }
    }
  });
});

describe("09-s3: every key head says its full name", () => {
  it("a screen with no named key column gets its column's full name as the head's note", () => {
    const s = keySpec({ id: "some-new-screen", columns: [{ key: "days_since_high", label: "Sessions since the high", format: "num0", align: "right", band: "This screen" }] }, null, () => "");
    expect(s!.about).toBe("Sessions since the high");
  });
  it("on a phone the List + chart head has no logo gap before COMPANY", () => {
    expect(css("adv659.css")).toMatch(/\.p1-root\.p1lc\[data-p1="chart"\] \.p1lc-h \.p1m-co\.p1m-co \{ padding-left: 0; \}/);
  });
});

// ---------------------------------------------------------------------------------------------------------------------------- i notes
describe("09-i1, 09-i2, 09-i3: the i notes of the Prism parts, the two views and Vs peers", () => {
  it("each pillar, Prism Fundamental and both trend views have a note that says what it reads; Vs peers says what is compared and that it describes the past", () => {
    for (const k of ["prism_final", "prism_fundamental", "prism_valuation", "prism_quality", "prism_risk", "prism_st_score", "prism_lt_score", "prism_st", "prism_lt"]) {
      expect(COL_TIP[k], k).toBeTruthy();
      expect(COL_TIP[k].length, k).toBeLessThanOrEqual(300);
      expect(COL_TIP[k], k).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
    }
    expect(PILLAR_TIP.prism_risk).toMatch(/higher Safety index means lower risk/);
    expect(ST_TIP).toMatch(/5 to 20 sessions/); expect(LT_TIP).toMatch(/6 to 18 months/);
    expect(INFO.sr_peer).toMatch(/last 12 months/); expect(INFO.sr_peer).toMatch(/past/);
  });
  it("the table heads of the Prism parts carry an i (09-i1, 09-i2)", async () => {
    mount("?preset=momentum-leaders&view=table");
    await screen.findByRole("table");
    const abouts = screen.getAllByRole("button", { name: /^About / }).map((b) => b.getAttribute("aria-label"));
    expect(abouts).toContain("About Prism Fundamental");
    expect(screen.getByRole("button", { name: "About Short term" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "About Long term" })).toBeTruthy();
  });
});

// ---------------------------------------------------------------------------------------------------------------------------- the table
describe("09-s18: the caption says what a sort covers", () => {
  it("'Select a column heading to sort the whole list.'", async () => {
    mount("?preset=momentum-leaders&view=table");
    const t = await screen.findByRole("table");
    expect(t.querySelector("caption")!.textContent).toMatch(/sort the whole list\.$/);
  });
});

describe("09-4: on a touch screen the # cell picks its row", () => {
  it("a tap anywhere in the # cell ticks the row (a 16 px box before); the sort buttons and i buttons get 40 px tap areas on a phone", async () => {
    const mm = vi.fn((q: string) => ({ matches: /pointer: coarse/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }));
    vi.stubGlobal("matchMedia", mm); window.matchMedia = mm as never;
    mount("?preset=momentum-leaders&view=table");
    const t = await screen.findByRole("table");
    const cell = t.querySelector<HTMLElement>("tbody tr td.psx-n")!;
    fireEvent.click(cell);
    expect(cell.querySelector<HTMLInputElement>("input.psx-pick")!.checked).toBe(true);
    const c = css("adv659.css");
    const touch = c.slice(c.indexOf("@media (max-width: 760px), (hover: none) and (pointer: coarse)"));
    expect(touch).toMatch(/th button\[aria-label\^="Sort by"\]::after[^{]*\{\s*content: ""; position: absolute; inset: 0; z-index: -1; \}/);   // the whole (sticky) heading cell, under its i
    expect(c).toMatch(/\.psx-screen table\.psx3-t \.info::after, [^{]*\{ inset: -13px; \}/);
    expect(c).toMatch(/\.psx-screen table\.psx3-t thead th button\.info, [^{]*\{ overflow: visible; \}/);   // premium.css clipped a group i to 18 px
    expect(touch).toMatch(/thead tr\.psx3-g th:not\(\.psx3-stk\)[^{]*\{ z-index: 5; \}/);
  });
});

describe("09-s21, 09-ph4, 09-g1, 09-s36: the pinned head, phone notes", () => {
  it("Expand pins the heading block as one, so no row sticks 20 px below the group row", () => {
    expect(css("adv659.css")).toMatch(/\.psx3-x \.psx3-xbody table\.psx3-t thead tr th \{ top: auto; \}/);
  });
  it("on a phone the 4-pillars fold stays on one line; on its side only the names row is pinned and each row is one line", () => {
    const c = css("adv659.css");
    expect(c).toMatch(/@media \(max-width: 1100px\) \{\s*\.psx-screen table\.psx3-t thead tr\.psx3-c th button\.fl-from\.psx3-hw \{ max-width: none; white-space: nowrap;/);   // phones and tablets (768: 101 px row)
    const land = c.slice(c.indexOf("@media (max-height: 500px) and (orientation: landscape)"));
    expect(land).toMatch(/thead tr\.psx3-g th \{ top: auto; \}/);
    expect(land).toMatch(/thead tr\.psx3-c th \{ top: 0; height: 42px; \}/);
    expect(land).toMatch(/tbody td \{ height: 44px; padding-top: 4px; padding-bottom: 4px; line-height: 1\.3;/);   // 52 px rows showed 4 at 740 x 360
    expect(land).toMatch(/\.psx-cn > small \{ display: none; \}/);
    expect(land).toMatch(/\.psx-cn \.psx3-tag\.prov \{ display: none; \}/);
  });
  it("a long i note on a phone stays within 60% of the screen and scrolls inside", () => {
    expect(css("adv659.css")).toMatch(/\.sx-root \.psx-ip, \.sx-root \.p1-root \.p1-ip \{ max-height: 60vh !important; max-height: 60dvh !important; overflow-y: auto !important;/);
  });
});

describe("09-2: the trend arrows on the type scale", () => {
  it("12 px like the sort arrows, not 11 px", () => {
    expect(css("screener555.css")).toMatch(/\.fl-tl > span \{ font-size: var\(--fs-12\); \}/);
  });
});

describe("09-s26: the Charts view's per-row choice steps aside below 600 px", () => {
  it("the choice carries fl-perrow, hidden under 600 px", async () => {
    mount("?preset=momentum-leaders&view=charts");
    const g = await screen.findByRole("group", { name: "Charts a row" });
    expect(g.classList.contains("fl-perrow")).toBe(true);
    expect(css("adv659.css")).toMatch(/@media \(max-width: 600px\) \{ \.psx-wallbar \.psx3-seg2\.fl-perrow \{ display: none; \} \}/);
  });
});

describe("09-ph5: the Changes view's chips scroll sideways on a phone", () => {
  it("one row, no wrap", () => {
    expect(css("adv659.css")).toMatch(/\.p1-root\[data-p1="track"\] \.p1ch-io \.p1-chips \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
});

// ---------------------------------------------------------------------------------------------------------------------------- Any figure
describe("09-s11: Columns › Any figure", () => {
  it("the figures are kept per screen, at most FIG_MAX, and asked for with the list", () => {
    let c = COLS_START;
    for (const k of ["pe", "roe", "pe"]) c = toggleFig(c, k, true);
    expect(c.figs).toEqual(["pe", "roe"]);
    c = toggleFig(c, "pe", false);
    expect(c.figs).toEqual(["roe"]);
    for (let i = 0; i < 12; i++) c = toggleFig(c, `f${i}`, true);
    expect(c.figs!.length).toBe(FIG_MAX);
    setScreenCols("momentum-leaders", { ...COLS_START, figs: ["roe", "BAD KEY", "pe"] });
    resetScreenColsCache();
    expect(screenColsOf("momentum-leaders").figs).toEqual(["roe", "pe"]);
    expect(detailPath("x", [], 0, undefined, null, undefined, ["roe", "pe"])).toBe("/api/screener/presets/x?fig=roe,pe");
  });
  it("the picker finds a figure by its words, offers only the reader's figures, and adds it", async () => {
    const set = vi.fn();
    render(<QueryClientProvider client={new QueryClient()}><FigurePicker chosen={[]} set={set} /></QueryClientProvider>);
    const box = screen.getByRole("searchbox", { name: "Find a figure to add" });
    fireEvent.change(box, { target: { value: "ro" } });
    await screen.findByText("ROE");
    expect(screen.getByText("ROCE")).toBeTruthy();
    fireEvent.change(box, { target: { value: "ev" } });
    await act(async () => {});
    expect(screen.queryByText("EV / EBITDA")).toBeNull();      // locked for this plan
    fireEvent.change(box, { target: { value: "p/e" } });
    fireEvent.click(within(await screen.findByText("P/E").then((b) => b.closest("label")!)).getByRole("checkbox"));
    expect(set).toHaveBeenCalledWith("pe", true);
  });
  it("on the page: a figure ticked in Columns is asked for and shown in the table", async () => {
    mount("?preset=momentum-leaders&view=table");
    await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: /Columns/ }));
    fireEvent.change(await screen.findByRole("searchbox", { name: "Find a figure to add" }), { target: { value: "roe" } });
    fireEvent.click(within((await screen.findByText("ROE")).closest("label")!).getByRole("checkbox"));
    await screen.findByRole("button", { name: "Sort by ROE" });
    expect(calls.some((u) => /fig=roe/.test(u))).toBe(true);
    const cols = listColumns([...BASE, col("roe", "ROE", "pct", "Your figures")] as PresetColumn[], COLS_START, { past: false });
    expect(cols[cols.length - 1].key).toBe("roe");
    expect(screen.getByRole("table").querySelector("tr.psx3-g")!.textContent).toContain("Your figures");      // its own group, with its i
  });
});
