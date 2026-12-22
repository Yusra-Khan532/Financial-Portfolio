// @vitest-environment jsdom
// Task #740 (Chinmay Jain, 14 Dec 2026), word for word: "mkae filters in mutual fund screener at top just like we have in mutual fund in sense of ui rest we
// need to have all filter options present / Dont touch or make changes in mutual fund page". The screener's left filter panel became the shared filter bar
// above the table (components/filterbar, as /funds since task #656). These tests prove: the bar is the shared one, at the top; every filter option of the
// old panel is still there and works; the shared bar and /funds are unchanged; the screener's own styles cannot reach another page.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ calls: [] as string[], phone: false }));
const hist = (edges: number[]) => ({ edges, bins: edges.slice(1).map((_, i) => i + 1), n: 10, m: 14 });
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    st.calls.push(path);
    if (path.startsWith("/api/mf/scores")) return { locked: false, total: 0, items: [] };
    if (path.startsWith("/api/mf/filters")) {
      const numeric: Record<string, unknown> = {};
      for (const k of ["aum", "age", "aum_share", "na_chg", "r1y", "r3y", "r5y", "ter", "vol3", "fall", "eq_pct", "n_hold", "top10", "max_hold", "cf_aum_mom"]) numeric[k] = hist([0, 1, 2, 5, 10]);
      return { totals: { schemes: 20, active: 18, withHistory: 10 }, amcs: [], categories: [], dataDate: "2026-10-20", screen: {
        total: 14, numeric, type: { equity: 9, debt: 5, hybrid: 0, solution: 0, other: 0 }, subs: [{ key: "mid-cap", label: "Mid Cap", tab: "equity", n: 4 }, { key: "liquid", label: "Liquid", tab: "debt", n: 5 }],
        cap: { mid: 4 }, style: { active: 14 }, mat: {}, struct: { open: 14 }, amcs: [{ name: "Axis Mutual Fund", n: 3 }, { name: "HDFC Mutual Fund", n: 4 }], house: { h3: 2 },
        plans: { Direct: 8, Regular: 5, Unspecified: 1 }, options: { Growth: 9, IDCW: 4, Other: 1 }, inst: { fund: 13, etf: 1 }, status: { active: 12, stopped: 2 }, fresh: { today: 10 },
        aumbasis: {}, aumrank: {}, exit: {}, chk: {}, chk_each: {}, tick: { has_hist3: 9, has_hist5: 6 }, rk: {}, tags: [{ tag: "defence", kind: "theme", label: "Defence & Aerospace", n: 2 }],
        sectors: [{ name: "Banks", n: 6 }], portfolio: { none: 4, latest: 8 }, cflow: {}, cstreak: {}, csize: {},
        built: { rows: 20, run: "2026-10-20", portfolioDate: "2026-09-30", flowMonth: "2026-09-01", tagged: 2, indexTagged: 0 }, scatter: { points: [], eligible: 0, shown: 0 }, flows: [] } };
    }
    return { total: 14, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [{ code: 1, name: "Alpha Mid Cap Fund", amc: "Alpha Mutual Fund", category: "Equity Scheme - Mid Cap Fund", plan: "Direct",
      option: "Growth", optionClass: "Growth", nav: 10, navDate: "2026-10-20", active: true, r1y: 5, r3y: 12, r5y: null, noReturns: null, ter: 0.6, aum: 1200, fall3y: -14, x: { risk: { vol3: 15 }, rank: {}, ex: {}, category: {} } }] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: {} }));
import { MfScreenerPage } from "../../pages/MfScreener";
import * as DEFS from "../../lib/mfScreenDefs";
import { GROUPS } from "./Panel";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const Where = () => <output data-testid="loc">{useLocation().search}</output>;
const mount = (at = "/funds/screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="*" element={<><MfScreenerPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
const loc = () => decodeURIComponent((screen.getByTestId("loc").textContent ?? "").replace(/\+/g, " "));
const bar = () => document.getElementById("fbar-mfscreen") as HTMLElement;
const read = (p: string) => readFileSync(join(__dirname, "..", "..", p), "utf8");
beforeEach(() => {
  st.calls = []; st.phone = false;
  try { localStorage.clear(); } catch { /* none */ }
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: st.phone && q.includes("max-width: 767px"), media: q, addEventListener() {}, removeEventListener() {} }));
});
afterEach(cleanup);

describe("task #740: the screener's filters are the shared filter bar, at the top", () => {
  it("the shared bar sits above the results; the left panel, its Show / Hide column and the sliding divider are gone", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(bar().classList.contains("fbar")).toBe(true);
    expect(bar().compareDocumentPosition(document.getElementById("mfs-results")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.querySelector(".mfs-pbar751")!.compareDocumentPosition(bar()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();   // the presets stay first, as before (task #751 A4: as their folded line)
    expect(screen.queryByRole("complementary", { name: "Filters" })).toBeNull();
    expect(document.querySelector(".mfs-layout, .mfs-side, .mfs-showf, .scr-split")).toBeNull();
    // the row reads as /funds' row: Search, then the drop-downs and the segmented Plan and Option, then More filters, Reset and Hide filters
    expect([...bar().querySelectorAll(".fb-row .fb-dl, .fb-row .fb-sl")].map((x) => x.textContent)).toEqual(["Search", "Fund type", "Fund house", "Plan", "Option", "Returns"]);
    expect([...bar().querySelectorAll(".fb-acts button")].map((b) => b.textContent)).toEqual(["+ More filters", "Reset", "Hide filters"]);
    expect(bar().querySelector(".fb-count")!.textContent).toBe("14 funds match");
    // the sort is on the table's own top line, as on /funds
    expect(within(document.getElementById("mfs-results")!).getByRole("button", { name: /^Sort: fund size, largest first/i })).toBeTruthy();
  });

  it("is the same component /funds, /etfs and the Mutual Fund Score screener use, used as it is", () => {
    const page = read("pages/MfScreener.tsx"), sb = read("mf/screen/ScreenBar.tsx");
    expect(page).toContain("<ScreenBar ");
    expect(sb).toContain('import { FilterBar, type FbPill } from "../../components/filterbar/FilterBar";');
    for (const f of ["mf/FundsBar.tsx", "etf/EtfBar.tsx", "mf/ScoreBar.tsx"]) expect(read(f)).toContain("FilterBar");
    expect(read("components/filterbar/FilterBar.tsx")).not.toMatch(/mfscreen|mfs-/);   // nothing of the screener inside the shared bar
  });

  it("the screener's own styles cannot reach /funds, /etfs or another page: every rule starts at one of its own classes", () => {
    const css = read("styles/mfscreen740.css").replace(/\/\*[\s\S]*?\*\//g, "");
    const selectors = [...css.matchAll(/([^{}]+)\{/g)].flatMap((m) => m[1].split(",")).map((x) => x.trim()).filter(Boolean);
    expect(selectors.length).toBeGreaterThan(10);
    for (const sel of selectors) expect(sel, sel).toMatch(/\.mfs-/);
    expect(css).not.toMatch(/\.fgx-/);   // fgx- classes are fgx.css's alone (fgxCss.test.ts)
  });

  it("/funds is not touched: its page and its bar do not know the screener's pieces", () => {
    for (const f of ["pages/Funds.tsx", "mf/FundsBar.tsx", "styles/funds656.css", "styles/filterbar656.css"]) expect(read(f), f).not.toMatch(/ScreenBar|mfscreen740|mfs-fb-|mfs-more740/);
  });
});

describe("task #740: every filter option of the old panel is still there", () => {
  /** every value of an option list the old panel drew (lib/mfScreenDefs), by its words */
  const LISTS = ["TYPE_OPTS", "PLAN_OPTS", "OPTION_OPTS", "INST_OPTS", "STATUS_OPTS", "FRESH_OPTS", "BASIS_OPTS", "AUMRANK_OPTS", "RK_BANDS", "HOUSE_OPTS", "CAP_OPTS", "STYLE_OPTS", "MAT_OPTS",
    "STRUCT_OPTS", "EXIT_OPTS", "PFDATE_OPTS", "CFLOW_OPTS", "CSTREAK_OPTS", "CSIZE_OPTS", "CHK_EACH", "TICK_FALL"] as const;
  it("the list above is every option list Panel.tsx draws (so a list added later is checked too)", () => {
    const imp = /import \{([^}]+)\} from "..\/..\/lib\/mfScreenDefs";/.exec(read("mf/screen/Panel.tsx"))![1];
    const lists = imp.split(",").map((x) => x.trim()).filter((x) => /_OPTS$|^CHK_EACH$|^TICK_FALL$|^RK_BANDS$/.test(x));
    expect([...lists].sort()).toEqual([...LISTS].sort());
  });

  it("on a phone the bar's sheet holds every filter at once: every choice of every list, every figure, every box", async () => {
    st.phone = true;
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(within(bar()).getByRole("button", { name: /^Filters/ }));
    const sheet = screen.getByRole("dialog", { name: "Filters" });
    const text = sheet.textContent!;
    for (const name of LISTS) for (const o of (DEFS as unknown as Record<string, DEFS.Opt[]>)[name]) {
      const word = name === "OPTION_OPTS" ? o.label.replace(/\s*\(.*\)$/, "") : o.label;   // the Option control reads "IDCW"; its tooltip names it in full
      expect(text, `${name}: ${o.label}`).toContain(word);
    }
    expect(within(sheet).getByRole("group", { name: "Option" }).querySelector('[title^="IDCW (payout, reinvestment)"]')).toBeTruthy();
    // the figures each slider works on (Returns, Risk, Cost, Asset split, Category market view) and the slider-only measures
    for (const w of ["Return", "Against category median", "Short-term change", "Calendar year", "Biggest monthly gain", "Months ahead of peers",
      "Volatility", "Volatility vs category", "Downside deviation", "Biggest fall", "Worst month", "Worst 12 months", "Months with a fall", "Time below high", "Downside capture", "Sharpe ratio",
      "Expense ratio", "Against category", "Regular − Direct", "Fee share of return", "Exit load %", "Equity", "Debt", "Cash", "Other",
      "Net assets, month", "Net assets, year", "Folios, month", "Share of industry",
      "Share of its category's size", "Net assets, change over the stored month-ends", "Age", "Launch date", "Number of holdings", "Top-10 concentration", "Largest single holding",
      "Industry exposure", "Holds this stock", "Portfolio date", "Rank inside its category", "Track record", "Has a 3-year return", "Has a 5-year return", "Fund house size",
      "Family view", "One row per fund family (plans and options collapsed)", "Data freshness", "Sub-category", "Defence & Aerospace", "5 of 5", "4 or more", "3 or more", "Each check",
      "Total score", "Performance", "Quality"]) expect(text, w).toContain(w);
    expect(within(sheet).getByPlaceholderText("Fund or fund house")).toBeTruthy();
    expect(within(sheet).getByPlaceholderText("Search sub-category")).toBeTruthy();
    expect(within(sheet).getByPlaceholderText("Search fund house")).toBeTruthy();
    expect(within(sheet).getByPlaceholderText("NSE symbol, e.g. RELIANCE")).toBeTruthy();
    expect(within(sheet).getByPlaceholderText("Find a filter, e.g. ELSS")).toBeTruthy();
    expect(within(sheet).getAllByLabelText(/^(From|To)$/)).toHaveLength(2);
    expect([...sheet.querySelectorAll(".mfs-sel select")].map((x) => x.textContent)).toEqual(["Any industryBanks (6)"]);   // Industry exposure (in its folded group)
    for (const l of ["Mid Cap", "Liquid", "Axis", "HDFC"]) expect(within(sheet).getByLabelText(new RegExp("^" + l), { selector: "input" })).toBeTruthy();
    // every group of the old panel, each where the bar puts it
    for (const g of GROUPS) expect(text, g.title).toContain(g.row ? (g.id === "type" ? "Fund type" : g.id === "subcat" ? "Sub-category" : g.id === "plan" ? "Plan" : g.row) : g.title);
  });
});

describe("task #740: the filters work from the bar", () => {
  it("Plan and Option: each choice toggles on its own (several can be on, as the chips were); All clears them", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const plan = within(bar()).getByRole("group", { name: "Plan" });
    expect([...plan.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Direct", "Regular", "Unspecified", "All"]);
    fireEvent.click(within(plan).getByRole("button", { name: "Direct" }));
    await waitFor(() => expect(loc()).toContain("plans=Direct"));
    fireEvent.click(within(within(bar()).getByRole("group", { name: "Plan" })).getByRole("button", { name: "Unspecified" }));
    await waitFor(() => expect(loc()).toContain("plans=Unspecified"));
    expect(loc()).toContain("plans=Direct");
    expect(within(bar()).getByRole("button", { name: "Remove Plan: Direct" })).toBeTruthy();
    fireEvent.click(within(within(bar()).getByRole("group", { name: "Plan" })).getByRole("button", { name: "All" }));
    await waitFor(() => expect(loc()).not.toContain("plans="));
    const opt = within(bar()).getByRole("group", { name: "Option" });
    expect([...opt.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Growth", "IDCW", "Other", "All"]);
    fireEvent.click(within(opt).getByRole("button", { name: "IDCW" }));
    await waitFor(() => expect(loc()).toContain("options=IDCW"));
    expect(within(within(bar()).getByRole("group", { name: "Option" })).getByRole("button", { name: "IDCW" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("Fund type, Fund house and Returns open from the row and edit the address; each choice shows as a removable pill", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(within(bar()).getByRole("button", { name: /^Fund type/ }));
    fireEvent.click(within(bar()).getByRole("radio", { name: /^Equity/ }));
    await waitFor(() => expect(loc()).toContain("group=equity"));
    fireEvent.click(within(bar()).getByLabelText(/^Mid Cap/, { selector: "input" }));
    await waitFor(() => expect(loc()).toContain("subs=mid-cap"));
    expect(within(bar()).getByRole("button", { name: /^Fund type/ }).textContent).toMatch(/Equity · Mid Cap/);
    fireEvent.click(within(bar()).getByRole("button", { name: /^Fund house/ }));
    fireEvent.click(within(bar()).getByLabelText(/^Axis/, { selector: "input" }));
    await waitFor(() => expect(loc()).toContain("amcs=Axis Mutual Fund"));
    expect(within(bar()).getByRole("button", { name: /^Fund house/ }).textContent).toMatch(/Axis/);
    fireEvent.click(within(bar()).getByRole("button", { name: /^₹25,000 to 1,00,000 Cr/ }));
    await waitFor(() => expect(loc()).toContain("house=h3"));
    fireEvent.click(within(bar()).getByRole("button", { name: /^Returns/ }));
    fireEvent.click(within(bar()).getByLabelText(/^Has a 5-year return/));
    await waitFor(() => expect(loc()).toContain("tick=has_hist5"));
    expect([...bar().querySelectorAll(".fb-pill")].map((p) => p.textContent!.replace("✕", ""))).toEqual(["Type: Equity", "Mid Cap", "Axis", "House size: ₹25,000 to 1,00,000 Cr", "Has a 5-year record"]);
    fireEvent.click(within(bar()).getByRole("button", { name: "Remove Axis" }));
    await waitFor(() => expect(loc()).not.toContain("amcs="));
  });

  it("More filters: its count says how many of its filters are on, it opens by itself then, and a group's choice applies", async () => {
    mount("/funds/screener?status=active&cap=mid"); await screen.findAllByText("Alpha Mid Cap Fund");
    const btn = within(bar()).getByRole("button", { name: /More filters/ });
    expect(btn.getAttribute("aria-expanded")).toBe("true");
    expect(btn.querySelector(".fb-n")!.textContent).toBe("2");
    const m = bar().querySelector(".mfs-more740") as HTMLElement;
    fireEvent.click(within(m).getByRole("button", { name: /^Investment style/ }));
    fireEvent.click(within(m).getByRole("button", { name: /^Active/ }));
    await waitFor(() => expect(loc()).toContain("style=active"));
    expect(within(bar()).getByRole("button", { name: /More filters/ }).querySelector(".fb-n")!.textContent).toBe("3");
  });

  it("the search box is in the bar; Reset clears the search and every filter", async () => {
    mount("/funds/screener?cap=mid"); await screen.findAllByText("Alpha Mid Cap Fund");
    const box = within(bar()).getByPlaceholderText("Fund or fund house");
    fireEvent.change(box, { target: { value: "axis" } });
    await waitFor(() => expect(loc()).toContain("q=axis"), { timeout: 2000 });
    expect(within(bar()).getByRole("button", { name: "Remove Search: axis" })).toBeTruthy();
    fireEvent.click(within(bar()).getByRole("button", { name: "Reset" }));
    await waitFor(() => expect(loc()).toBe(""));
    expect((within(bar()).getByPlaceholderText("Fund or fund house") as HTMLInputElement).value).toBe("");
    expect((within(bar()).getByRole("button", { name: "Reset" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("Hide filters folds the bar to one line with the pills, remembered for the screener only", async () => {
    mount("/funds/screener?cap=mid"); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(within(bar()).getByRole("button", { name: "Hide filters" }));
    expect(bar().classList.contains("fb-min")).toBe(true);
    expect(within(bar()).getByRole("button", { name: /^Filters \(1\)/ })).toBeTruthy();
    expect(localStorage.getItem("finlit-fbar-mfscreen")).toBe("hidden");
    expect(localStorage.getItem("finlit-fbar-funds")).toBeNull();   // /funds keeps its own choice
  });

  it("Save screen stays, by the result", async () => {
    mount("/funds/screener?cap=mid"); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(within(document.getElementById("mfs-results")!).getByRole("button", { name: "Save screen" })).toBeTruthy();
  });
});
