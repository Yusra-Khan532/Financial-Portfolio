// @vitest-environment jsdom
// Task #131 (14 Nov 2026, the team's design pack "finlit-02-fund-screener"): one test per change C-1 to C-12 and the pack's "Done when" list.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ calls: [] as string[], gold: true }));
const hist = (edges: number[]) => ({ edges, bins: edges.slice(1).map((_, i) => i + 1), n: 10, m: 14 });
const ROW = (code: number, name: string, category: string) => ({ code, name, amc: "Alpha Mutual Fund", category, plan: "Direct", option: "Growth", optionClass: "Growth", nav: 10, navDate: "2026-10-20", change: 0.2, active: true,
  r1y: 5, r3y: 12, r5y: null, noReturns: null, ter: 0.6, aum: 1200, fall3y: -14, x: { risk: { vol3: 15 }, rank: { "3y": { rank: 2, of: 9 } }, ex: {}, category: {} } });
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    st.calls.push(path);
    if (path.startsWith("/api/mf/scores")) return { locked: false, total: 2, items: [{ code: 1, final: 72.1, label: "Healthy", status: "RATED", reason: null }, { code: 2, final: null, label: null, status: "NOT RATED", reason: "Not scored: too young." }] };
    if (path.startsWith("/api/mf/filters")) {
      const numeric: Record<string, unknown> = {};
      for (const k of ["aum", "age", "r1y", "r3y", "r5y", "ter", "ter_rel", "vol3", "fall", "sharpe", "eq_pct"]) numeric[k] = hist([0, 1, 2, 5, 10]);
      return { totals: { schemes: 20, active: 18, withHistory: 10 }, amcs: [], categories: [], dataDate: "2026-10-20", screen: {
        total: 14, numeric, type: { equity: 9, debt: 5 }, subs: [{ key: "mid-cap", label: "Mid Cap", tab: "equity", n: 4 }, { key: "liquid", label: "Liquid", tab: "debt", n: 5 }], cap: { mid: 4 }, style: { active: 14, passive: 0 },
        mat: {}, struct: { open: 14 }, amcs: [{ name: "Axis Mutual Fund", n: 3 }], house: {}, plans: { Direct: 14 }, options: { Growth: 14 }, inst: { fund: 14, etf: 0 }, status: { active: 14, stopped: 0 }, fresh: {},
        aumbasis: {}, aumrank: {}, exit: {}, chk: {}, chk_each: {}, tick: {}, rk: {}, tags: [], sectors: [], portfolio: {}, cflow: {}, cstreak: {}, csize: {},
        built: { rows: 20, run: "2026-10-20", portfolioDate: "2026-09-30", flowMonth: "2026-09-01", tagged: 2, indexTagged: 0 },
        scatter: { points: [[1, "Alpha Mid Cap Fund", 10, 12, "equity"], [2, "Beta Liquid Fund", 6.8, 0.2, "debt"], [3, "Gamma Balanced", -12, 9, "hybrid"]], eligible: 1137, shown: 400 },
        flows: [{ key: "liquid", label: "Liquid", months: ["2026-09", "2026-10"], net: [-95743, 70534] }, { key: "flexi", label: "Flexi Cap", months: ["2026-09", "2026-10"], net: [6702, 4980] },
          { key: "fof-overseas", label: "FoF Overseas", months: ["2026-09", "2026-10"], net: [-159, -370] }] } };
    }
    return { total: 2, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [ROW(1, "Alpha Mid Cap Fund", "Equity Scheme - Mid Cap Fund"), ROW(2, "Beta Liquid Fund", "Debt Scheme - Liquid Fund")] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: (p: string) => (p === "gold" ? st.gold : true), upgrade: vi.fn(), toast: vi.fn() }), TIER: {} }));
import { MfScreenerPage } from "../../pages/MfScreener";
import { flowRows, axisPct, flowHelp, RISK_RETURN_HELP } from "./Graphics";
import { GROUPS, findGroup, planOn } from "./Panel";
import { DEFAULTS } from "../../lib/mfScreen";
import { SORTS } from "../../lib/mfScreenDefs";
// task #660 part S: a heading now holds its i (an "i" button) and, for a phone, an aria-hidden short word; the heading's name is the rest
const headText = (th: Element) => { const c = th.cloneNode(true) as Element; c.querySelectorAll(".info, [aria-hidden=true]").forEach((x) => x.remove()); return c.textContent!; };

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const Where = () => <output data-testid="loc">{useLocation().search}</output>;
const mount = (at = "/funds/screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="*" element={<><MfScreenerPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
// task #740: the filters are the shared filter bar above the table; most groups are under its "+ More filters"
const bar = () => document.getElementById("fbar-mfscreen") as HTMLElement;
const more = () => { if (!bar().querySelector(".mfs-more740")) fireEvent.click(within(bar()).getByRole("button", { name: /More filters/ })); return bar().querySelector(".mfs-more740") as HTMLElement; };
/** Task #533: Result at a glance is closed on arrival; Show opens it. */
const openGlance = () => fireEvent.click(screen.getByRole("button", { name: "Show" }));
const setNarrow = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on && q.includes("max-width: 767px"), media: q, addEventListener() {}, removeEventListener() {} }));   // the shared bar's phone width
const css = readFileSync(join(__dirname, "..", "..", "styles", "mfscreen.css"), "utf8");
beforeEach(() => { st.calls = []; st.gold = true; setNarrow(false); try { localStorage.clear(); } catch { /* none */ } });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("task #131: the Mutual Fund Screener as the team's design", () => {
  it("C-1 the 11 presets (task #356: in five labelled rows); the one that is on is dark and its filters show as chips; clicking again turns it off", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("button", { name: /^Preset screens/ }));   // task #751 A4: the presets open on request
    expect(document.querySelectorAll(".mfs-presets .mfs-preset")).toHaveLength(11);
    expect([...document.querySelectorAll(".mfs-pgrp .mfs-pg")].map((x) => x.textContent)).toEqual(["Equity", "Debt", "Index and themes", "Hybrid", "Mutual Fund Score"]);
    fireEvent.click(screen.getByRole("button", { name: /Defence and aerospace funds/ }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("tags=defence"));
    expect(screen.getByRole("button", { name: /Defence and aerospace funds/ }).className).toContain("is-on");
    expect(within(bar()).getByRole("button", { name: /^Remove .*efence/ })).toBeTruthy();   // task #740: a pill of the shared bar
    fireEvent.click(screen.getByRole("button", { name: /Defence and aerospace funds/ }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).not.toContain("tags=defence"));
    expect(css).toMatch(/\.mfs-preset\.is-on \{ background: var\(--text\)/);
    expect(css).not.toMatch(/\.mfs-prow \{ flex-wrap: nowrap/);
  });
  it("C-2 'Find a filter' at the top of More filters jumps to the matching group and opens it; a group of the filter row is named (task #740)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const m = more();
    const find = within(m).getByPlaceholderText("Find a filter, e.g. ELSS");
    expect(m.querySelector(".mfs-find")!.compareDocumentPosition(m.querySelector('[data-fgx="score"]')!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const costBtn = () => within(m).getByRole("button", { name: /^Cost/ });
    expect(costBtn().getAttribute("aria-expanded")).toBe("false");
    fireEvent.change(find, { target: { value: "expense" } });
    await waitFor(() => expect(costBtn().getAttribute("aria-expanded")).toBe("true"), { timeout: 2000 });
    expect(within(m).getByRole("status").textContent).toMatch(/Opened Cost/);
    fireEvent.change(find, { target: { value: "elss" } });
    expect(within(m).getByRole("status").textContent).toBe("Sub-category is in the filter row: open Fund type.");
    fireEvent.change(find, { target: { value: "zzzz" } });
    expect(within(m).getByRole("status").textContent).toMatch(/No filter matches “zzzz”/);
    expect([findGroup("ELSS")?.id, findGroup("worst fall")?.id, findGroup("expense")?.id, findGroup("x")]).toEqual(["subcat", "risk", "cost", null]);
    expect(findGroup("unspecified")?.row).toBe("Plan and Option"); expect(findGroup("still publishing")?.id).toBe("status");
  });
  it("C-3 the filter row (task #740: as /funds) and More filters' groups under the four headings (task #358), all folded, none on (task #369)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const row = bar().querySelector(".fb-row") as HTMLElement;
    expect([...row.querySelectorAll(".fb-dl, .fb-sl")].map((x) => x.textContent)).toEqual(["Search", "Fund type", "Fund house", "Plan", "Option", "Returns"]);
    const m = more();
    const heads = [...m.querySelectorAll(".fgx-g .fgx-t")].map((x) => x.textContent);
    expect(heads).toEqual(GROUPS.filter((g) => !g.row).map((g) => g.title)); expect(heads).toHaveLength(13);
    expect(GROUPS).toHaveLength(18);
    expect([...m.querySelectorAll(".mfs-sec")].map((x) => x.textContent)).toEqual(["Quick shortlist", "Start here · What and how", "Risk, returns and cost", "Narrow down"]);   // task #372: the score first
    const first = m.querySelector(".fgx-g")!; expect(first.getAttribute("data-fgx")).toBe("score");   // task #372: the topmost filter, with a crown
    expect(first.querySelector(".fgx-gi")).not.toBeNull();
    expect(heads.slice(0, 4)).toEqual(["FinLit Mutual Fund Score", "Instrument and status", "Risk", "Cost"]);
    const open = [...m.querySelectorAll(".fgx-g")].map((g) => g.classList.contains("is-open"));
    expect(open.every((o) => !o)).toBe(true);
    expect(within(m).getByRole("button", { name: /^Instrument and status/ }).textContent).not.toMatch(/\d+ on/);
    expect(within(bar()).getByRole("button", { name: /More filters/ }).textContent).not.toMatch(/\d/);
    expect(planOn(DEFAULTS)).toBe(0);
    expect(planOn({ ...DEFAULTS, plans: ["Direct"], status: "active" })).toBe(2);
    expect(within(m).queryByRole("button", { name: /^Data quality and lists/ })).toBeNull();   // task #368: off the list
    fireEvent.click(within(m).getByRole("button", { name: /^Debt maturity band/ }));
    expect(m.textContent).toMatch(/The band SEBI sets for the category/);
  });
  it("C-4 a Sort button with a short menu replaces the native select; same choices; Mutual Fund Score sort has no Gold tag", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(document.querySelector(".fgx-sort select")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Sort: fund size, largest first/i }));
    const items = within(screen.getByRole("menu", { name: "Sort by" })).getAllByRole("menuitemradio").map((b) => b.textContent!.replace("✓", ""));
    expect(items).toHaveLength(SORTS.length); expect(items).toContain("Mutual Fund Score, high to low"); expect(items.join(" ")).not.toMatch(/SIP|XIRR/);   // task #530: no SIP return (XIRR) sort
    expect(document.body.textContent).not.toMatch(/\(Gold\)/);
    fireEvent.click(screen.getByRole("menuitemradio", { name: /expense ratio, low to high/i }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("sort=ter"));
  });
  it("task #369: nothing is preselected: no chip, every scheme asked for (every plan, option and status), a chosen filter shows as a chip", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(bar().querySelectorAll(".fb-pill")).toHaveLength(0);   // task #740: the shared bar's pills
    expect(bar().querySelector(".fb-applied")!.textContent).not.toMatch(/Default view|Direct plan|Growth option|Still publishing/);
    // the list request (the bug: it asked for plans=Direct, options=Growth, status=active, 1,719 funds on 24 Nov 2026)
    const list = new URL(st.calls.find((c) => c.startsWith("/api/mf?"))!, "http://x").searchParams;
    expect(list.getAll("plans")).toEqual([]); expect(list.getAll("options")).toEqual([]); expect(list.get("option")).toBe("All"); expect(list.get("status")).toBe("both");
    expect(screen.getByTestId("loc").textContent).toBe("");
    // task #740: in the filter bar only the neutral "All" choices are pressed in Plan and Option, and in More filters' Status
    for (const g of ["Plan", "Option"]) {
      const on = [...within(bar()).getByRole("group", { name: g }).querySelectorAll('[aria-pressed="true"]')].map((b) => b.textContent!.replace("✓", ""));
      expect(on, g).toEqual(["All"]);
    }
    fireEvent.click(within(more()).getByRole("button", { name: /^Instrument and status/ }));
    const on = [...within(more()).getByRole("group", { name: "Status" }).querySelectorAll('[aria-pressed="true"]')].map((b) => b.textContent!.replace("✓", ""));
    expect(on).toEqual(["All"]);
    expect([...within(more()).getByRole("group", { name: "Instrument" }).querySelectorAll('[aria-pressed="true"]')]).toHaveLength(0);
    // choosing one turns it on as a removable pill
    fireEvent.click(within(within(more()).getByRole("group", { name: "Status" })).getByRole("button", { name: /Still publishing/ }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toContain("status=active"));
    fireEvent.click(within(bar()).getByRole("button", { name: "Remove Still publishing" }));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toBe(""));
  });
  it("C-6 Result at a glance has both parts behind Show / Hide (task #533: closed on arrival, Show opens it, Hide closes it)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(screen.getByRole("heading", { name: "Result at a glance" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Return against risk" })).toBeNull();
    openGlance();
    expect(screen.getByRole("heading", { name: "Return against risk" })).toBeTruthy(); expect(screen.getByRole("heading", { name: "Where the money is moving" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(screen.queryByRole("heading", { name: "Return against risk" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(screen.getByRole("heading", { name: "Return against risk" })).toBeTruthy();
  });
  it("C-7 dots coloured by type with a legend, a dashed 0% line, signed axis labels and a label on hover or focus; the 'does not rank it' note stays", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund"); openGlance();
    const fig = document.querySelector(".mfs-fig")!;
    expect([...fig.querySelectorAll(".dot")].map((d) => d.getAttribute("class"))).toEqual(["dot t-equity", "dot t-debt", "dot t-hybrid"]);
    expect([...fig.querySelectorAll(".mfs-sc-key li")].map((l) => l.textContent)).toEqual(["Equity", "Hybrid", "Debt"]);
    expect([...fig.querySelectorAll("svg text")].map((t) => t.textContent)).toContain("−10%");   // the axis label carries its sign
    expect(axisPct(-10)).toBe("−10%"); expect(axisPct(0)).toBe("0%");
    expect(css).toMatch(/\.mfs-sc \.ax0 \{[^}]*stroke-dasharray/);
    fireEvent.focus(fig.querySelectorAll("a")[0]);
    expect(within(fig as HTMLElement).getByRole("status").textContent).toMatch(/Alpha Mid Cap Fund.*Return, 3 years a year: \+10\.0%.*Volatility, 3 years: 12\.0%/);
    expect(fig.textContent).toMatch(/the 400 largest of the 1,137 that have both figures/);
    // task #450: the reading note is kept behind the (i) on the heading, not printed under the picture
    expect(fig.querySelector("figcaption")).toBeNull(); expect(fig.textContent).not.toMatch(/does not rank it/);
    expect(screen.getByRole("button", { name: "What is Return against risk?" })).toBeTruthy();
    expect(RISK_RETURN_HELP.what! + " " + RISK_RETURN_HELP.read!).toMatch(/Across: volatility, 3 years · Up: return, 3 years a year\. .*does not rank it/);
  });
  it("C-8 flow bars diverge from a centre line on one scale, largest first; a category far above the rest is drawn to the edge and marked 'bar cut'", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund"); openGlance();
    const list = screen.getByRole("list", { name: /Net flow by category/ });
    expect([...list.querySelectorAll(".mfs-fl-n")].map((x) => x.textContent)).toEqual(["Liquid", "Flexi Cap", "FoF Overseas"]);
    expect([...list.querySelectorAll(".mfs-fl-v")].map((x) => x.textContent)).toEqual(["+₹70,534 Cr", "+₹4,980 Cr", "−₹370 Cr"]);
    expect(list.querySelectorAll("em")).toHaveLength(1); expect(list.querySelector("em")!.textContent).toBe("bar cut");
    // task #450: the note is behind the (i) on "Where the money is moving", not printed under the bars
    expect(document.querySelector(".mfs-fl-note")).toBeNull(); expect(document.body.textContent).not.toMatch(/Money in on the right/);
    expect(screen.getByRole("button", { name: "What is Where the money is moving?" })).toBeTruthy();
    const help = flowHelp([{ key: "liquid", label: "Liquid", months: ["2026-09", "2026-10"], net: [-95743, 70534] }, { key: "flexi", label: "Flexi Cap", months: ["2026-09", "2026-10"], net: [6702, 4980] }])!;
    expect(`${help.what} ${help.note}`).toBe("Money in on the right, money out on the left. Each bar is the category's latest month (Oct 2026). Liquid funds take in far more than any other category, so its bar is cut.");
    expect(flowHelp([])).toBeNull(); expect(flowHelp(undefined)).toBeNull();
    const rows = flowRows([{ key: "a", label: "A", months: ["2026-10"], net: [100] }, { key: "b", label: "B", months: ["2026-09", "2026-10"], net: [50, null] }, { key: "c", label: "C", months: ["2026-10"], net: [null] }]);
    expect(rows.map((r) => [r.key, r.month, r.cut, r.width])).toEqual([["a", "2026-10", false, 1], ["b", "2026-09", false, 0.5]]);   // the latest month with a figure; none at all: dropped
  });
  it("C-9 a Mutual Fund Score column after the fund name: the score with its band word for Gold; a lock below Gold, never a value", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => th.textContent!.trim());
    expect(heads[0]).toMatch(/Fund/); expect(heads[1]).toMatch(/^Mutual Fund Score/);
    // task #542 (item 54): the one score badge, a whole number (72.1 reads 72) then the word
    await waitFor(() => expect(document.querySelector(".mfs-table tbody tr td.mfs-hs .sbx")!.textContent).toBe("72Healthy"));
    cleanup(); st.gold = false; st.calls = [];
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(document.querySelector(".mfs-table tbody tr td.mfs-hs .ico, .mfs-table tbody tr td.mfs-hs svg")).toBeTruthy();
    expect(document.querySelector(".mfs-table tbody")!.textContent).not.toMatch(/72\.1/);
    expect(document.querySelector(".mfs-table tbody .sbx")).toBeNull();   // task #542: no badge, so no value, below Gold
    expect(st.calls.some((c) => c.startsWith("/api/mf/scores"))).toBe(false);
  });
  it("C-10 a tick box before each fund name; the compare bar appears under the table (up to 4)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("checkbox", { name: "Compare Alpha Mid Cap Fund" }));
    const bar = screen.getByRole("region", { name: "Funds chosen to compare" });
    expect(bar.textContent).toMatch(/Alpha Mid Cap Fund/); expect((within(bar).getByRole("button", { name: /Compare 1 fund/ }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: "Compare Beta Liquid Fund" }));
    expect((within(bar).getByRole("button", { name: /Compare 2 funds/ }) as HTMLButtonElement).disabled).toBe(false);
    expect(document.querySelector(".mfs-tw")!.compareDocumentPosition(bar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("C-11 the Fund column stays frozen while the table scrolls sideways", () => {
    expect(css).toMatch(/\.mfs-table th\.mfs-n \{[^}]*position: sticky; left: 0;/);
  });
  it("C-12 on a phone (task #740: as /funds) the bar is one 'Filters' button opening a bottom sheet with every filter", async () => {
    setNarrow(true);
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(bar().classList.contains("fb-phone")).toBe(true);
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(within(bar()).getByRole("button", { name: /^Filters/ }));
    const sheet = screen.getByRole("dialog", { name: "Filters" });
    expect(within(sheet).getByPlaceholderText("Fund or fund house")).toBeTruthy();
    expect(within(sheet).getByPlaceholderText(/Find a filter/)).toBeTruthy();
    for (const g of ["Plan", "Option"]) expect(within(sheet).getByRole("group", { name: g })).toBeTruthy();
    expect([...sheet.querySelectorAll(".fgx-g .fgx-t")].map((x) => x.textContent)).toEqual(GROUPS.filter((g) => !g.row).map((g) => g.title));
    expect(within(sheet).getByRole("button", { name: "Done" })).toBeTruthy();
  });
  it("the table's columns carry the pack's names, and each fund reads 'house · Plan · Option' then its category (task #453: the NAV has its own column)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => headText(th).replace(/[▲▼]/g, "").trim());
    expect(heads.slice(1)).toEqual(["Mutual Fund Score", "NAV", "1 year", "3 yrs a year", "5 yrs a year", "Expense", "Size", "Volatility 3 yrs", "Biggest fall", "Rank 3 yrs"]);   // task #530: no SIP XIRR columns (task #484 had added them)
    const cell = document.querySelector(".mfs-table tbody th.mfs-n")!;
    expect(cell.querySelectorAll("small")[0].textContent).toMatch(/^Alpha Mutual Fund/);
    expect(cell.querySelector(".mfs-nav")!.textContent).toMatch(/^Mid Cap/);
    expect(cell.textContent).not.toMatch(/NAV/);                                   // moved, not duplicated
    const nav = document.querySelector(".mfs-table tbody td.mfs-navc")!;
    expect(nav.textContent).toMatch(/^₹?10(\.0+)?20 Oct$/);                         // the value, then the day it is for
  });
  it("carries the AMFI risk line with the disclaimer (the pack's common rules)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(document.querySelector(".mfs-fine")!.textContent).toMatch(/Mutual fund investments are subject to market risks; read all scheme-related documents carefully\./);
  });
  it("keeps the disclaimer and uses no advice wording", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const text = document.body.textContent || "";
    expect(text).toMatch(/Not investment advice/i);
    expect(text).not.toMatch(/\b(buy|sell|accumulate|avoid|recommended|best)\b/i);
  });
});
void act;
