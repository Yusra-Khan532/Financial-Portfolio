// @vitest-environment jsdom
// The Stock screener (task #64, file 04, with tasks #73, #74 and #75): the short head and ready-made screens, Your rules (rule cards, the picker, quick
// ranges, the funnel, Type rules, the one Sector filter), the nine standard columns with a "Your rules" band, the colour note, the side panel's figures,
// and the address that holds the whole screen.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cellTone, chipColumn, colourColumns, colourNote, decodeState, defaultColumns, emptyReason, encodeRatios, encodeState, norm, standardColumns, tableColumns, toBody, type Catalog, type MetricInfo } from "../lib/proscreen";
import { quickRanges, scaleOf, startRange } from "../components/screener/RuleCard";
import { InfoProvider } from "../components/Info";

const ui = vi.hoisted(() => ({ upgrade: vi.fn(), toast: vi.fn() }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ upgrade: ui.upgrade, toast: ui.toast, plan: "silver" }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" }, basic: { n: "Basic" } } }));
const admin = vi.hoisted(() => ({ on: true, user: null as null | { id: string } }));
vi.mock("../lib/auth", () => ({ limitsFor: () => ({ screens: 5 }), useAuth: () => ({ isAdmin: admin.on, user: admin.user }) }));
vi.mock("../three/support", () => ({ supports3d: () => false, whenIdle: () => () => {} }));
// the chart itself is tested on its own (ChartPanel.test.tsx): here only what the page hands it
vi.mock("../components/screener/ChartPanel", () => ({ ChartPanel: ({ row, extra, onClose, onStep }: { row: { symbol: string }; extra?: React.ReactNode; onClose: () => void; onStep?: (d: 1 | -1) => void }) => (
  <aside aria-label="Chart panel"><h2>{row.symbol}</h2><button onClick={onClose}>Close panel</button><button onClick={() => onStep?.(1)}>Next company</button>{extra}</aside>) }));
import { bandRowShows, bandsOf, ScreenerPro } from "./ScreenerPro";

const STATS = { min: 0, p10: 5, p25: 10, p50: 20, p75: 40, p90: 60, max: 100, n: 4000, hist: [1, 2, 3, 2, 1], p5: 2, p95: 80, scale: "linear" as const, hist30: Array.from({ length: 30 }, (_, i) => 30 - i) };
const M = (key: string, label: string, o: Partial<MetricInfo> = {}): MetricInfo => ({ key, label, unit: "x", better: "lower", tier: "basic", say: `${label} explained`, digits: 1, locked: false, hidden: false, variants: null, stats: STATS, ...o });
const VAR = (b: string) => ({ now: b, "3y": `${b}_avg_3y`, "5y": `${b}_avg_5y`, "7y": `${b}_avg_7y` });
const STD = ["price", "market_cap", "pe", "roe", "roce", "sales_cagr_3y", "debt_to_equity", "ret_1y"];
const wide = (c: Catalog): Catalog => ({ ...c, standardColumns: STD });   // a catalogue whose table opens with many columns (the tests of cells, colours and the column menu)
const catalog = (lockSilver = false, plan: "basic" | "silver" | "gold" = lockSilver ? "basic" : "silver"): Catalog => ({
  plan, total: 5813, withReport: 5000, updatedAt: "2026-10-30T00:00:00Z", sectors: [], industries: [], indices: [], caps: [{ name: "Large", n: 204 }, { name: "Mid", n: 386 }, { name: "Small", n: 5244 }],
  // task #283: FinLit Prism's words only; below Gold they come locked (the server sends no count and no score group)
  bands: ["strong", "healthy", "average", "weak", "poor"].map((k) => ({ key: k, label: k[0].toUpperCase() + k.slice(1), locked: plan !== "gold", n: 10 })), limits: { rows: null, export: true },
  defaultColumns: ["market_cap", "price"], standardColumns: ["market_cap"],   // task #145: the table opens with the company and its market cap only
  groups: [
    { id: "valuation", label: "Valuation", tier: "basic", metrics: [
      M("pe", "P/E", { variants: VAR("pe") }), M("pb", "P/B", { tier: "silver", locked: lockSilver, variants: VAR("pb") }), M("dividend_yield", "Dividend yield", { unit: "%", better: "higher" }),
      ...["pe", "pb"].flatMap((b) => ["3y", "5y", "7y"].map((p) => M(`${b}_avg_${p}`, `${b === "pe" ? "P/E" : "P/B"}, ${p.toUpperCase()} average`, { hidden: true, tier: "silver", locked: lockSilver })))] },
    { id: "profitability", label: "Profitability", tier: "basic", metrics: [M("roe", "Return on equity", { unit: "%", better: "higher" }), M("roce", "Return on capital employed", { unit: "%", better: "higher" })] },
    { id: "growth", label: "Growth", tier: "basic", metrics: [M("sales_cagr_3y", "Sales growth, 3 years a year", { unit: "%", better: "higher", tier: "silver", locked: lockSilver })] },
    { id: "health", label: "Financial health", tier: "basic", metrics: [M("debt_to_equity", "Debt to equity", { better: "lower" })] },
    { id: "returns", label: "Returns", tier: "basic", metrics: [M("ret_1d", "1-day change", { unit: "%", better: "higher" }), M("ret_1y", "1-year return", { unit: "%", better: "higher" })] },
    { id: "size", label: "Size & price", tier: "basic", metrics: [M("market_cap", "Market cap", { unit: "Cr", better: "none" }), M("price", "Share price", { unit: "Rs", better: "none" })] },
  ],
});
const READY = { asOf: "2026-11-12T00:00:00Z", total: 5813, screens: [
  { id: "large", label: "Large, established companies", says: "Market cap above ₹1,00,000 Cr", tier: "basic", group: "everyday", count: 123, state: { ranges: { market_cap: { min: 100000 } } } },
  { id: "lowdebt", label: "Low debt", says: "Debt to equity below 0.5×", tier: "basic", group: "everyday", count: 3552, state: { ranges: { debt_to_equity: { max: 0.5 } } } },
  { id: "value", label: "Value picks", says: "P/E under 15× and P/B under 2×", tier: "silver", group: "silver", count: 1265, state: { ranges: { pe: { min: 0.1, max: 15 }, pb: { min: 0.1, max: 2 } } } },
  { id: "pz_strong", label: "Prism Strong", says: "Companies FinLit Prism rates Strong", tier: "gold", group: "model", count: 211, state: { ranges: {}, bands: ["strong"] } },
  { id: "pz_compound", label: "Quality and growth (Prism)", says: "Companies Prism rates high on both Quality and Growth & Profitability", tier: "gold", group: "model", count: 300 },
] };
type Body = { ratios?: { num: string; den: string; show: string }[]; columns: string[]; filters: Record<string, unknown>; sort: { key: string; dir: string }; cats?: Record<string, string[]>; model_screen?: string; model_screens?: string[]; q?: string; offset?: number };
const st = vi.hoisted(() => ({ funnel: undefined as unknown, facets: undefined as unknown, many: 0, total: 0, cat: null as unknown, bodies: [] as Body[] }));

const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.pathname + l.search}</output>; };
const mount = (qs = "") => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/screener" + qs]}><Routes><Route path="/screener" element={<><ScreenerPro /><Where /></>} /><Route path="/login" element={<Where />} /></Routes></MemoryRouter></QueryClientProvider>);
};
const loc = () => screen.getByTestId("loc").textContent || "";
const table = () => document.querySelector(".ssw-t") as HTMLElement;
const heads = () => Array.from(table().querySelectorAll("thead tr.ssw-hd th button")).map((b) => (b.getAttribute("aria-label") || b.textContent || "").replace(/^Sort by /, "").replace(/\s*[▲▼▾]$/, "").trim());
const ruleHeads = () => Array.from(table().querySelectorAll("thead tr.ssw-hd th.rb button")).map((b) => (b.getAttribute("aria-label") || "").replace(/^Sort by /, ""));
const colBtn = () => screen.getByRole("button", { name: /^Columns/ }).textContent;
const ready = () => waitFor(() => expect(table()).toBeTruthy());
const last = () => st.bodies.filter((b) => !b.q || b.q === "").at(-1)!;
const rulesPanel = () => screen.getByRole("complementary", { name: "Filters" });
/** Task #243 (pack S): the left panel's tabs; the ready-made screens and Custom ratio each sit in their own tab. */
const openTab = (n: RegExp) => fireEvent.click(screen.getByRole("tab", { name: n }));
const addRule = async (label: string) => {
  fireEvent.click(screen.getByRole("button", { name: "+ Add a rule" }));
  const dlg = await screen.findByRole("dialog", { name: "Add a rule" });
  fireEvent.change(within(dlg).getByRole("searchbox", { name: "Find a filter" }), { target: { value: label } });
  fireEvent.click(within(dlg).getByRole("button", { name: `Add ${label}` }));
};

beforeEach(() => {
  admin.user = null;
  st.cat = catalog(); st.bodies = []; st.many = 0; st.total = 0; st.funnel = undefined; st.facets = undefined; localStorage.clear(); ui.upgrade.mockClear(); ui.toast.mockClear();
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as never;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (String(url).includes("/api/screener/catalog")) return new Response(JSON.stringify(st.cat), { status: 200 });
    if (String(url).includes("/api/screener/ready")) return new Response(JSON.stringify(READY), { status: 200 });
    if (String(url).includes("/api/screener/dates")) return new Response(JSON.stringify({ prismAsOf: "2026-12-05", pricesAt: "2026-12-04T10:31:38+00:00" }), { status: 200 });
    if (String(url).includes("/api/screener/ratio-stats")) return new Response(JSON.stringify({ have: 4, total: 5, p2: 1, p5: 1, p25: 2, p50: 3, p75: 4, p95: 5, p98: 5, hist30: Array(30).fill(1), scale: "linear", values: [1, 2, 3, 4], example: null }), { status: 200 });
    if (!String(url).includes("/api/screener/query")) return new Response("{}", { status: 404 });
    const body = JSON.parse(String(init?.body || "{}")) as Body; st.bodies.push(body);
    if (st.many) return new Response(JSON.stringify({ total: st.total || st.many, offset: body.offset ?? 0, limit: 25, capped: false, columns: body.columns, took: 3, funnel: st.funnel, rows: Array.from({ length: st.many }, (_, i) => (
      { symbol: "S" + ((body.offset ?? 0) + i), name: "Company " + i, sector: null, cap: "Large", band: null, full: true, v: Object.fromEntries(body.columns.map((c: string) => [c, i + 1])) })) }), { status: 200 });
    const total = st.funnel && (st.funnel as { after: number }[]).some((s) => s.after === 0) ? 0 : 2;
    return new Response(JSON.stringify({ total, offset: 0, limit: 25, capped: false, columns: body.columns, took: 3, funnel: st.funnel, facets: st.facets, rows: total === 0 ? [] : [
      { symbol: "AAA", name: "Alpha", sector: null, cap: "Large", band: "strong", pband: "healthy", full: true, v: Object.fromEntries(body.columns.map((c: string) => [c, c === "ret_1d" ? 1.5 : 12])) },
      { symbol: "BBB", name: "Beta", sector: null, cap: "Mid", band: "watch", full: true, v: Object.fromEntries(body.columns.map((c: string) => [c, c === "pe" ? null : c === "ret_1d" ? -0.4 : 8])) }] }), { status: 200 });
  }));
});
afterEach(cleanup);

describe("the head and the ready-made screens (file 04 §2, §8)", () => {
  it("opens with the site's page header, the four screener boxes and the ready-made screens in their own tab (task #243, pack H and S)", async () => {
    mount(); await ready();
    expect(screen.getByRole("heading", { level: 1, name: "Stock screener" })).toBeTruthy();
    const boxes = screen.getByRole("navigation", { name: "Screeners" });
    expect(within(boxes).getAllByRole("link").map((a) => a.textContent)).toEqual(["Stock screener", "Advanced stock screener", "Query builder"]);   // task #283: no Basic stock screener   // page names only: no tier tags
    expect(document.querySelector(".ssy, nav.fst, .ssw-head")).toBeNull();                      // the section above the results, the old tab strip and head card are gone
    expect(screen.getByRole("tab", { name: "Your rules", selected: true })).toBeTruthy();        // Your rules is open on load
    openTab(/^Ready-made/);
    const card = await screen.findByRole("button", { name: /^Large, established companies: Market cap above ₹1,00,000 Cr, 123 companies today/ });
    expect(card.textContent).toMatch(/123/);
    expect(document.querySelector(".fgx-kpi, .kpi")).toBeNull();                 // the stat tiles and the tall hero are gone
  });

  it("Custom ratio (task #64 Part 3): + Build a ratio opens the drawer over the page; Add puts a rule card, a chip, a column and the address; the old panel is gone", async () => {
    st.cat = catalog(false, "gold");                                                                 // Gold and Platinum only (CR-0)
    mount(); await ready();
    openTab(/Custom ratio/);
    expect(screen.getByRole("tabpanel", { name: /Custom ratio/ }).textContent).toContain("Up to 3 at a time.");   // N-9 (the tab's intro, task #243 S5)
    const b = screen.getByRole("button", { name: /\+ Build a ratio/ });
    expect(b.tagName).toBe("BUTTON"); expect(b.className).toMatch(/btn primary/);
    expect(document.getElementById("scr-ratio")).toBeNull();
    fireEvent.click(b);
    const dlg = screen.getByRole("dialog", { name: "Build a custom ratio" });
    expect(document.getElementById("scr-ratio")).toBeNull();                                         // a drawer, not a section that pushes the table down
    expect(within(dlg).queryByRole("checkbox")).toBeNull();                                          // every figure is listed at once (14 Nov, N-1)
    fireEvent.click(within(dlg).getByRole("button", { name: /^P\/E/ }));
    fireEvent.click(within(dlg).getByRole("button", { name: /^Return on equity/ }));
    fireEvent.click(await within(dlg).findByRole("radio", { name: "No condition, just the column" }));
    fireEvent.click(within(dlg).getByRole("button", { name: "Add the column" }));
    expect(screen.queryByRole("dialog", { name: "Build a custom ratio" })).toBeNull();
    openTab(/^Your rules/);
    expect(screen.getByRole("group", { name: "Custom ratio: P/E to return on equity" })).toBeTruthy();
    expect(screen.getByText("P/E to return on equity (column)")).toBeTruthy();
    await waitFor(() => expect(loc()).toContain("cr="));
    await waitFor(() => expect(st.bodies.at(-1)!.ratios?.[0]).toMatchObject({ num: "pe", den: "roe", show: "times" }));
    expect(screen.queryByRole("button", { name: /Run screener/ })).toBeNull();
  });
  it("a metric screen adds its rules to Your rules as editable cards, shows as on, and turns off again (task #64 P-4)", async () => {
    mount(); await ready();
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /More screens/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Value picks:/ }));
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 15 }, pb: { min: 0.1, max: 2 } }));
    expect(screen.getByRole("button", { name: /^Value picks:.*, on$/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("tab", { name: /^Ready-made\s*1 on$/ })).toBeTruthy();                     // task #243 (S2): the tab reads "1 on"
    openTab(/^Your rules/);
    const panel = rulesPanel();
    expect(within(panel).getByRole("group", { name: "Ready-made screens on: 1" }).textContent).toContain("Value picks");   // S3: listed at the top of Your rules
    expect(within(panel).getByRole("group", { name: "P/E" })).toBeTruthy();
    expect((within(panel).getByLabelText("P/E to") as HTMLInputElement).value).toBe("15");
    expect(screen.getByText("Screen: Value picks")).toBeTruthy();
    expect(screen.getByText(/match all 2 rules · Of 5,813 listed · 1 ready-made screen on/)).toBeTruthy();
    fireEvent.click(within(panel).getByRole("button", { name: "Turn off the Value picks screen" }));   // the × on its pill: only its own rules go
    await waitFor(() => expect(screen.queryByText("Screen: Value picks")).toBeNull());
    expect((within(rulesPanel()).getByLabelText("P/E to") as HTMLInputElement).value).toBe("");   // (an earlier answer for no rules is served from the cache)
  });

  it("screens stack: each adds its rules to the reader's, the stricter range wins, and turning one off takes away only its own (task #64 P-4)", async () => {
    mount(); await ready();
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /More screens/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Value picks:/ }));              // P/E 0.1 to 15
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 15 }, pb: { min: 0.1, max: 2 } }));
    openTab(/^Your rules/);
    fireEvent.change(within(rulesPanel()).getByLabelText("P/E to"), { target: { value: "10" } });   // the reader tightens it: it becomes the reader's own
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 10 }, pb: { min: 0.1, max: 2 } }));
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /Everyday/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Low debt:/ }));                  // a second screen on top: both apply
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 10 }, pb: { min: 0.1, max: 2 }, debt_to_equity: { max: 0.5 } }));
    expect(screen.getByText("2 on", { selector: ".xsp-allon b" })).toBeTruthy();
    expect(screen.getByText(/· 2 ready-made screens on/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remove Screen: Value picks" }));         // off from its chip: P/B goes; the reader's own P/E and Low debt stay
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 10 }, debt_to_equity: { max: 0.5 } }));
    fireEvent.click(screen.getByRole("button", { name: "Turn all off" }));
    await waitFor(() => expect(last().filters).toEqual({ pe: { min: 0.1, max: 10 } }));
  });

  it("a screen on FinLit Prism sends only its id: no cut-off is on the page or in the request, and two stack", async () => {
    st.cat = { ...catalog(false, "gold"), bandModel: "prism" }; mount(); await ready();
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /On FinLit Prism/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Quality and growth \(Prism\):/ }));
    await waitFor(() => expect(last().model_screens).toEqual(["pz_compound"]));
    expect(last().filters).toEqual({});
    openTab(/^Your rules/);
    expect(within(rulesPanel()).getByRole("group", { name: /Screen on FinLit Prism: Quality and growth/ }).textContent).toMatch(/cut-offs stay on the server/);
    expect(document.body.textContent).not.toMatch(/70\+|Quality 70|FinLit IQ/);
    await waitFor(() => expect(new URLSearchParams((screen.getByTestId("loc").textContent || "").split("?")[1]).get("s")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Turn off Quality and growth (Prism)" }));
    await waitFor(() => expect(within(rulesPanel()).queryByRole("group", { name: /Screen on FinLit Prism/ })).toBeNull());
    await waitFor(() => expect(new URLSearchParams((screen.getByTestId("loc").textContent || "").split("?")[1]).get("s")).toBeNull());   // nothing of it is left in the address
  });

  it("below Gold there is no group of screens on a score (task #283), and a screen above the plan asks to upgrade instead of running", async () => {
    st.cat = catalog(true); mount(); await ready();
    openTab(/^Ready-made/);
    expect(screen.queryByRole("tab", { name: /On FinLit Prism|FinLit IQ|FinLit model/ })).toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: /More screens/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Value picks:.*part of Silver/ }));
    expect(ui.upgrade).toHaveBeenCalledWith("silver", expect.stringMatching(/Value picks/));
    expect(st.bodies.some((b) => b.cats?.band?.length)).toBe(false);
  });

  it("My screens: Save screen lists it, Open brings back the same rules, Delete removes it", async () => {
    mount(); await ready();
    await addRule("Return on equity");
    fireEvent.click(screen.getByRole("button", { name: "Save screen" }));   // task #500: exact, as the (i) beside it is "What is Save screen?"
    fireEvent.change(screen.getByLabelText("Screen name"), { target: { value: "My ROE" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /My screens/ }));
    expect(screen.getByText("My ROE")).toBeTruthy();
    openTab(/^Your rules/);
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: "Clear all" }));
    await waitFor(() => expect(within(rulesPanel()).queryByRole("group", { name: "Return on equity" })).toBeNull());
    openTab(/^Ready-made/);
    fireEvent.click(within(screen.getByText("My ROE").closest("li") as HTMLElement).getByRole("button", { name: "Open" }));   // the card is open again: no rules are left
    await waitFor(() => expect((within(rulesPanel()).getByLabelText("Return on equity from") as HTMLInputElement).value).toBe("40"));
    expect(screen.getByText(/Started from My ROE/)).toBeTruthy();
    openTab(/^Ready-made/);                                                                       // opening it moved to Your rules (task #243)
    fireEvent.click(screen.getByRole("button", { name: "Delete My ROE" }));                // still open: the visitor opened the card themselves
    expect(screen.queryByText("My ROE")).toBeNull();
  });
});

describe("task #64 Part 4: the panel and the header", () => {
  it("S-1 (task #364): the panel shows how many filters there are and every group, under its topic, as a closed accordion with its count; opening one lists its filters", async () => {
    mount(); await ready();
    expect(document.querySelector(".srt-total")?.textContent).toBe("11 filters in 6 groups");          // hidden period variants are not counted; task #283: no group of the retired score
    expect([...document.querySelectorAll(".srt-h")].map((h) => h.textContent)).toEqual(["Valuation & financial performance", "Returns & business performance"]);
    expect([...document.querySelectorAll(".srt-at")].map((h) => h.textContent)).toEqual(["Valuation", "Profitability", "Growth", "Financial health", "Size & price", "Returns"]);
    expect(document.querySelectorAll(".srt-b").length).toBe(0);                                         // all closed until clicked
    expect(screen.queryByRole("link", { name: /Custom ratio/ })).toBeNull();                              // task #243 (S3): Custom ratio left the groups for its own tab
    fireEvent.click(screen.getByRole("button", { name: /^Profitability/ }));
    const body = document.getElementById("srt-b-profitability")!;
    expect(within(body).getByRole("checkbox", { name: "Return on equity" })).toBeTruthy();                    // task #402: a checkbox and a range arrow, no + Add
    expect(within(body).getByRole("button", { name: "Set a range for Return on equity" })).toBeTruthy();
    expect(within(body).queryByRole("button", { name: /^\+ Add$|^Add Return on equity$/ })).toBeNull();
  });
  it("S-1: a group with rules set says how many are on, and its filter is ticked", async () => {
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 15 } } }), "market_cap", "desc")); await ready();
    const h = screen.getByRole("button", { name: /^Profitability/ });
    expect(h.textContent).toMatch(/1 on/);
    expect(h.getAttribute("aria-expanded")).toBe("true");                                        // task #415: a group with a range on opens by itself, its range in the dropdown
    expect((within(document.getElementById("srt-b-profitability")!).getByRole("checkbox", { name: "Return on equity" }) as HTMLInputElement).checked).toBe(true);
  });
  it("task #364: the search narrows every group at once and opens the ones that match", async () => {
    mount(); await ready();
    fireEvent.change(screen.getByPlaceholderText("Search filters: debt, ROE…"), { target: { value: "roe" } });
    expect([...document.querySelectorAll(".srt-at")].map((h) => h.textContent)).toEqual(["Profitability"]);
    expect(within(document.getElementById("srt-b-profitability")!).getByRole("checkbox", { name: "Return on equity" })).toBeTruthy();
  });
  describe("task #402: each filter is a checkbox (its column, every figure) and a down arrow (its range)", () => {
    it("ticking shows the column with no filter; unticking takes it off", async () => {
      mount(); await ready();
      fireEvent.click(screen.getByRole("button", { name: /^Profitability/ }));
      const box = within(document.getElementById("srt-b-profitability")!).getByRole("checkbox", { name: "Return on equity" }) as HTMLInputElement;
      expect(box.checked).toBe(false);
      fireEvent.click(box);
      await waitFor(() => expect(ruleHeads()).toEqual(["Return on equity"]));
      expect(box.checked).toBe(true);
      expect(last().filters ?? {}).toEqual({});                                                    // all values: nothing filtered
      fireEvent.click(box);
      await waitFor(() => expect(ruleHeads()).toEqual([]));
      expect(box.checked).toBe(false);
    });
    it("the arrow opens the range under the row; setting a range ticks the box and filters", async () => {
      mount(); await ready();
      fireEvent.click(screen.getByRole("button", { name: /^Profitability/ }));
      const body = document.getElementById("srt-b-profitability")!;
      const arrow = within(body).getByRole("button", { name: "Set a range for Return on equity" });
      expect(arrow.getAttribute("aria-expanded")).toBe("false");
      fireEvent.click(arrow);
      expect(arrow.getAttribute("aria-expanded")).toBe("true");
      const rbox = document.getElementById(arrow.getAttribute("aria-controls")!)!;
      fireEvent.change(within(rbox).getByLabelText("Return on equity from"), { target: { value: "20" } });
      await waitFor(() => expect(last().filters).toEqual({ roe: { min: 20 } }));
      expect((within(body).getByRole("checkbox", { name: "Return on equity" }) as HTMLInputElement).checked).toBe(true);
    });
  });
  describe("task #415: a filter's range card is only in its dropdown, never outside it above the list", () => {
    const cards = () => [...rulesPanel().querySelectorAll("[data-rule]")].map((e) => ({ key: e.getAttribute("data-rule"), inside: !!e.closest(".srt-rbox") }));
    it("ticking a filter draws no card above the list; its arrow opens the one card, inside the dropdown", async () => {
      mount(); await ready();
      fireEvent.click(screen.getByRole("button", { name: /^Profitability/ }));
      const body = document.getElementById("srt-b-profitability")!;
      fireEvent.click(within(body).getByRole("checkbox", { name: "Return on equity" }));
      await waitFor(() => expect(ruleHeads()).toEqual(["Return on equity"]));
      expect(cards()).toEqual([]);                                                                 // before: a P/E-style card appeared above "N filters in N groups"
      fireEvent.click(within(body).getByRole("button", { name: "Set a range for Return on equity" }));
      expect(cards()).toEqual([{ key: "roe", inside: true }]);                                     // one card, in the dropdown
      expect(document.querySelector(".srt-total")!.compareDocumentPosition(rulesPanel().querySelector("[data-rule]")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    });
    it("+ Add a rule and a typed rule open the filter's group and its range in the dropdown, with no card outside", async () => {
      mount(); await ready();
      await addRule("Return on equity");
      expect(screen.getByRole("button", { name: /^Profitability/ }).getAttribute("aria-expanded")).toBe("true");
      expect(cards()).toEqual([{ key: "roe", inside: true }]);
      fireEvent.change(screen.getByPlaceholderText("Or type: pe < 20 and roe > 15"), { target: { value: "pb < 3" } });
      fireEvent.submit(screen.getByPlaceholderText("Or type: pe < 20 and roe > 15").closest("form")!);
      await waitFor(() => expect(cards()).toEqual([{ key: "pb", inside: true }, { key: "roe", inside: true }]));
      expect(screen.getByRole("button", { name: /^Valuation/ }).getAttribute("aria-expanded")).toBe("true");
      fireEvent.click(within(rulesPanel()).getByRole("button", { name: "Remove the rule on P/B" }));   // × takes the rule off and closes the box it opened
      await waitFor(() => expect(cards()).toEqual([{ key: "roe", inside: true }]));
    });
  });
  it("S-9 / task #542 item 18: the header's date chip is the screener family's one line, from /api/screener/dates", async () => {
    st.cat = { ...catalog(), pricesAt: "2026-12-05T21:02:01Z", scoresAt: "2026-12-05T21:17:51Z" };   // when rows were written: no longer the line's source
    mount(); await ready();
    await waitFor(() => expect(document.querySelector(".xsh-date")?.textContent).toBe("Prism scores 5 Dec 2026 · Prices of the 4 Dec close"));   // task #243 (H): the date chip in the head bar
  });
  it("S-5: the results table has no First column / Last column slider", async () => {
    mount(); await ready();
    expect(screen.queryByText("First column")).toBeNull();
    expect(document.querySelector(".ssw-res .hs-range")).toBeNull();
  });
});

describe("task #64, from task #192: each list is named by the level of its values (12 macro sectors, 59 industries)", () => {
  const withLists = () => ({ ...catalog(), sectors: [{ name: "Financial Services", n: 708 }, { name: "Commodities", n: 573 }],
    industries: [{ name: "Banks", sector: "Financial Services", n: 41 }, { name: "Ferrous Metals", sector: "Commodities", n: 77 }],
    indices: [{ code: "NIFTY50", label: "NIFTY 50", n: 50 }] });
  it("the box is Sector, industry and index (task #259), the filter Industry: All 2, and the results say Name · Size, as each row shows", async () => {
    st.cat = withLists();
    mount(); await ready();
    expect(screen.getByRole("heading", { name: "Sector, industry and index" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Industry and index" })).toBeNull();
    expect(screen.getByRole("button", { name: "Industry: All 2" })).toBeTruthy();
    expect(screen.queryByText("All sectors")).toBeNull();
    expect(table().querySelector("thead tr.ssw-hd th.stick small")?.textContent).toBe("Name · Size");
    expect(table().querySelector("tbody tr td.stick small")?.textContent).toBe("Alpha · Large");      // the row: the company's name and size
  });
  it("a picked industry is counted as an industry, and no box title is read twice by a screen reader", async () => {
    st.cat = withLists();
    mount(); await ready();
    fireEvent.click(screen.getByRole("button", { name: "Industry: All 2" }));
    fireEvent.click(screen.getByRole("checkbox", { name: /Banks/ }));
    expect(await screen.findByRole("button", { name: "Industry: 1 picked" })).toBeTruthy();       // not "Industry: Industry: 1 picked"
    expect(screen.getByRole("button", { name: "Index: any (1 lists)" })).toBeTruthy();            // not "Index: Index: any"
    await waitFor(() => expect(last().cats?.industry).toEqual(["Banks"]));
  });
});

describe("Tell me when a company joins (file 04 §9)", () => {
  it("a visitor is asked to sign in first and comes back to the same screen", async () => {
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 40 } } }), "market_cap", "desc")); await ready();
    fireEvent.click(screen.getByRole("button", { name: "Tell me when a company joins" }));
    expect(ui.toast).toHaveBeenCalledWith(expect.stringMatching(/Sign in/));
    await waitFor(() => expect(screen.getByTestId("loc").textContent).toMatch(/^\/login\?next=%2Fscreener%3Fs%3D/));
  });
  it("a member saves the screen with messages on; My screens shows it and turns them off; Save screen alone stays quiet", async () => {
    admin.user = { id: "u1" };
    mount(); await ready();
    await addRule("Return on equity");
    fireEvent.click(screen.getByRole("button", { name: "Tell me when a company joins" }));
    expect(screen.getByRole("group", { name: "Tell me when a company joins" }).textContent).toMatch(/joined or left/);
    fireEvent.change(screen.getByLabelText("Screen name"), { target: { value: "Told" } });
    fireEvent.click(screen.getByRole("button", { name: "Save and tell me" }));
    fireEvent.click(screen.getByRole("button", { name: "Save screen" }));   // task #500: exact, as the (i) beside it is "What is Save screen?"
    fireEvent.change(screen.getByLabelText("Screen name"), { target: { value: "Quiet" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    const kept = JSON.parse(localStorage.getItem("finlit-saved-screens") || "[]") as { name: string; notify?: boolean }[];
    expect(kept.find((x) => x.name === "Told")!.notify).toBe(true); expect(kept.find((x) => x.name === "Quiet")!.notify).toBe(false);
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /My screens/ }));
    const on = screen.getByRole("button", { name: "Messages for Told: on" });
    fireEvent.click(on);
    expect(screen.getByRole("button", { name: "Messages for Told: off" }).getAttribute("aria-pressed")).toBe("false");
  });
});

describe("the table (file 04 §5)", () => {
  it("task #631 S1: with the standard Market cap column alone the header is one row, not 'Company · Market cap' twice", async () => {
    mount(); await ready();
    expect(heads()).toEqual(["Company", "Market cap"]);
    expect(table().querySelector("thead tr.ssw-band")).toBeNull();   // before: a band row "Company | Market cap" over the same names
    expect(table().querySelectorAll("thead tr")).toHaveLength(1);
  });
  it("task #631 S1: the band row shows only when it adds something (the technical scale, rules, custom ratios)", () => {
    expect(bandRowShows(bandsOf(["market_cap"]), 0, 0)).toBe(false);
    expect(bandRowShows(bandsOf(["market_cap", "prism_final"]), 0, 0)).toBe(false);   // one column a band: the band names repeat the columns
    expect(bandRowShows(bandsOf(["market_cap", "pe", "pb"]), 0, 0)).toBe(false);     // "2 columns" said nothing (task #660, B7)
    expect(bandRowShows(bandsOf(["market_cap", "prism_st_score"]), 0, 0)).toBe(true); // "1 technical pillar −100 to +100": the scale
    expect(bandRowShows(bandsOf(["market_cap"]), 1, 0)).toBe(true);                   // "Your rules"
    expect(bandRowShows(bandsOf(["market_cap"]), 0, 1)).toBe(true);                   // "Custom ratios"
  });
  it("opens with the company and its market cap only (task #145); the other columns come from the Columns menu", async () => {
    mount(); await ready();
    expect(heads()).toEqual(["Company", "Market cap"]);
    expect(st.bodies[0].columns).toEqual(["market_cap"]);
    expect(colBtn()).toBe("Columns · 1 ▾");
    expect(document.querySelectorAll(".ssw-t tbody tr").length).toBe(2);
  });

  it("the older wide set still works when the server sends it: LTP carries the day's change", async () => {
    st.cat = wide(catalog()); mount(); await ready();
    expect(heads()).toEqual(["Company", "Share price", "Market cap", "P/E", "Return on equity", "Return on capital employed", "Sales growth, 3 years a year", "Debt to equity", "1-year return"]);
    expect(Array.from(table().querySelectorAll("thead tr.ssw-hd th button")).map((b) => b.childNodes[0].textContent?.trim())).toContain("LTP");
    expect(st.bodies[0].columns).toEqual([...STD, "ret_1d"]);                       // the day's change comes with the price, without a column of its own
    expect(table().querySelector("tbody tr td:nth-child(2)")!.textContent).toMatch(/\+1\.5%/);
  });

  it("Gold sees FinLit Prism (column, rule group), never the FinLit IQ (tasks #64 P-1, #100)", async () => {
    const g = catalog(false, "gold");
    st.cat = { ...g, bandModel: "prism", standardColumns: ["market_cap", "prism_final", "prism_st_score", "prism_lt_score"],
      bands: ["strong", "healthy", "average", "weak", "poor"].map((k) => ({ key: k, label: k[0].toUpperCase() + k.slice(1), locked: false, n: 5 })),
      groups: [...g.groups.filter((x) => x.id !== "model"), { id: "prism", label: "FinLit Prism", tier: "gold", metrics: [M("prism_final", "Fundamental Prism score", { unit: "pts", better: "higher", tier: "gold" }), M("prism_st_score", "Short-term technical", { unit: "pts", better: "higher", tier: "gold" }), M("prism_lt_score", "Long-term technical", { unit: "pts", better: "higher", tier: "gold" })] }] };
    mount(); await ready();
    await waitFor(() => expect(heads()).toContain("Fundamental Prism score"));
    expect(heads().slice(-3)).toEqual(["Fundamental Prism score", "Short-term technical", "Long-term technical"]);   // task #141
    const cell = table().querySelector("tbody td.ssw-iq")!;
    expect(cell.querySelector(".ssw-sc.healthy")!.textContent).toBe("12"); expect(cell.textContent).toMatch(/Healthy/);   // the Prism word, from the row's pband
    const tech = Array.from(table().querySelectorAll("tbody tr:first-child td.ssw-iq")).slice(1);   // task #141: the two technical views follow the Prism score, each a signed pill with its word
    expect(tech.length).toBe(2);
    for (const c of tech) { expect(c.querySelector(".ssw-sc")!.textContent).toBe("+12"); expect((c.querySelector("small")!.textContent ?? "").length).toBeGreaterThan(2); }
    expect(within(rulesPanel()).queryByRole("group", { name: "FinLit Prism rating" })).toBeNull();   // task #143: the rating box is gone from Your rules
    for (const el of [table(), rulesPanel()]) expect(el.textContent).not.toMatch(/FinLit IQ|Mixed|Watch/);   // (the ready-made list here is a fixed sample)
    expect(table().querySelector("thead tr.ssw-band th.xst-b-tech")!.textContent).toBe("FinLit Prism · 2 technical pillars−100 to +100");   // task #243 (T1, owner's v3 request 8)
    openTab(/^Ready-made/); expect(screen.getByRole("tab", { name: /On FinLit Prism/ })).toBeTruthy();
    expect(st.bodies[st.bodies.length - 1].columns).toContain("prism_final");
  });

  it("Gold opens with the market cap and the two technical views; Fundamental Prism score is one click away in the Columns menu (tasks #145, #141)", async () => {
    const g = catalog(false, "gold");
    st.cat = { ...g, bandModel: "prism", standardColumns: ["market_cap", "prism_st_score", "prism_lt_score"],
      groups: [...g.groups.filter((x) => x.id !== "model"), { id: "prism", label: "FinLit Prism", tier: "gold", metrics: [M("prism_final", "Fundamental Prism score", { unit: "pts", better: "higher", tier: "gold" }), M("prism_st_score", "Short-term technical", { unit: "pts", better: "higher", tier: "gold" }), M("prism_lt_score", "Long-term technical", { unit: "pts", better: "higher", tier: "gold" })] }] };
    mount(); await ready();
    await waitFor(() => expect(heads()).toEqual(["Company", "Market cap", "Short-term technical", "Long-term technical"]));
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    expect(within(document.querySelector(".pl-colmenu") as HTMLElement).getByRole("checkbox", { name: /^Fundamental Prism score$/ })).toBeTruthy();
  });

  // Task #143 (14 Nov 2026): "remove this section from stock screnner" (the FinLit Prism rating chips: Strong, Healthy, Average, Weak, Poor). The founder: both plans,
  // so Gold's FinLit Prism rating box and Silver's FinLit IQ rating box are gone; a rating set by a ready-made screen still shows as a pill you can clear.
  it("Your rules has no rating box on any plan: no FinLit Prism rating (Gold), no FinLit IQ rating (Silver, Basic) (task #143)", async () => {
    for (const [plan, prism] of [["gold", true], ["silver", false], ["basic", false]] as const) {
      const g = catalog(plan === "basic", plan);
      st.cat = prism ? { ...g, bandModel: "prism", bands: ["strong", "healthy", "average", "weak", "poor"].map((k) => ({ key: k, label: k[0].toUpperCase() + k.slice(1), locked: false, n: 5 })) } : g;
      const v = mount(); await ready();
      const panel = rulesPanel();
      expect(within(panel).getByRole("heading", { name: "Market cap" })).toBeTruthy();   // task #243: Market cap, not Size
      expect(within(panel).getByRole("heading", { name: "Rules on numbers" })).toBeTruthy();
      for (const name of ["FinLit Prism rating", "FinLit IQ rating"]) expect(within(panel).queryByRole("group", { name })).toBeNull();
      expect([...panel.querySelectorAll(".ssw-sec h3")].map((h) => h.textContent)).not.toContainEqual(expect.stringMatching(/rating/i));
      v.unmount();
    }
  });

  it("task #144: Gold's Prism total is 'Fundamental Prism score'; once added, 'Added · Edit' takes you to its card, whose boxes keep 0 to 100", async () => {
    const g = catalog(false, "gold");
    st.cat = { ...g, bandModel: "prism", standardColumns: [...STD, "prism_final"],
      bands: ["strong", "healthy", "average", "weak", "poor"].map((k) => ({ key: k, label: k[0].toUpperCase() + k.slice(1), locked: false, n: 5 })),
      groups: [...g.groups.filter((x) => x.id !== "model"), { id: "prism", label: "FinLit Prism", tier: "gold", metrics: [
        M("prism_final", "Fundamental Prism score", { unit: "pts", better: "higher", tier: "gold", scale: [0, 100] }),
        M("prism_st_score", "Prism short-term view", { unit: "pts", better: "higher", tier: "gold", scale: [-100, 100] })] }] };
    mount(); await ready();
    await addRule("Fundamental Prism score");
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Add a rule" })).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "+ Add a rule" }));             // open the list again: the filter is there, marked as added, and it can be pressed
    const dlg = await screen.findByRole("dialog", { name: "Add a rule" });
    fireEvent.change(within(dlg).getByRole("searchbox", { name: "Find a filter" }), { target: { value: "Prism Fundamental" } });
    const added = within(dlg).getByRole("button", { name: "Fundamental Prism score is added: go to its rule" });
    expect(added.textContent).toBe("Added · Edit");
    fireEvent.click(added);
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Add a rule" })).toBeNull());   // the list closes
    const from = screen.getByRole("spinbutton", { name: "Fundamental Prism score from" }), to = screen.getByRole("spinbutton", { name: "Fundamental Prism score to" });
    await waitFor(() => expect(document.activeElement).toBe(from));                    // the cursor is in its From box, ready to type
    expect(from.getAttribute("min")).toBe("0"); expect(from.getAttribute("max")).toBe("100");
    expect(from.closest("[data-rule]")!.querySelector(".ssr-scale")!.textContent).toBe("0 to 100");
    fireEvent.change(from, { target: { value: "60" } }); fireEvent.change(to, { target: { value: "150" } });   // a figure past the scale is kept at its end
    await waitFor(() => expect(last().filters.prism_final).toEqual({ min: 60, max: 100 }));
    fireEvent.change(from, { target: { value: "-5" } });
    await waitFor(() => expect(last().filters.prism_final).toEqual({ min: 0, max: 100 }));
  });

  it("task #144: a technical view keeps -100 to +100, and a figure with no fixed scale is not limited", async () => {
    const g = catalog(false, "gold");
    st.cat = { ...g, bandModel: "prism", standardColumns: STD, groups: [...g.groups.filter((x) => x.id !== "model"), { id: "prism", label: "FinLit Prism", tier: "gold", metrics: [
      M("prism_st_score", "Prism short-term view", { unit: "pts", better: "higher", tier: "gold", scale: [-100, 100] })] }] };
    mount(); await ready();
    await addRule("Prism short-term view");
    const from = await screen.findByRole("spinbutton", { name: "Prism short-term view from" });
    expect(from.closest("[data-rule]")!.querySelector(".ssr-scale")!.textContent).toBe("\u2212100 to +100");
    fireEvent.change(from, { target: { value: "-250" } });
    await waitFor(() => expect((last().filters.prism_st_score as { min?: number } | undefined)?.min).toBe(-100));
    await addRule("Dividend yield");
    expect((await screen.findByRole("spinbutton", { name: "Dividend yield from" })).hasAttribute("max")).toBe(false);
  });

  it("on the Basic plan only the columns the plan can see are asked for", async () => {
    st.cat = catalog(true); mount(); await ready();
    expect(st.bodies[0].columns).not.toContain("sales_cagr_3y"); expect(st.bodies[0].columns).not.toContain("overall");
  });

  it("the results table has the enlarge arrow, and enlarging opens the same table in a dialog", async () => {
    st.cat = wide(catalog()); mount(); await ready();
    fireEvent.click(await screen.findByRole("button", { name: /Enlarge table: Stock screener results/ }));
    const dlg = await screen.findByRole("dialog", { name: "Stock screener results" });
    expect(within(dlg).getAllByRole("columnheader").length).toBeGreaterThan(9);
    fireEvent.click(within(dlg).getByRole("button", { name: /Close enlarged table/ }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Stock screener results" })).toBeNull());
  });

  it("a saved column choice wins over the standard set, and Back to the standard set brings it back", async () => {
    localStorage.setItem("finlit.screener.cols", JSON.stringify(["market_cap", "roe"]));
    mount(); await ready();
    expect(heads()).toEqual(["Company", "Market cap", "Return on equity"]);
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.click(screen.getByRole("button", { name: "Back to the standard set" }));
    await waitFor(() => expect(heads()).toHaveLength(2));   // the standard set is the company and its market cap (task #145)
    expect(localStorage.getItem("finlit.screener.cols")).toBeNull();
  });

  it("removing a standard column is remembered", async () => {
    st.cat = wide(catalog()); mount(); await ready();
    fireEvent.click(screen.getByRole("button", { name: /^Columns/ }));
    fireEvent.click(within(document.querySelector(".pl-colmenu") as HTMLElement).getByRole("checkbox", { name: /^Share price$/ }));
    await waitFor(() => expect(heads()).not.toContain("Share price"));
    expect(JSON.parse(localStorage.getItem("finlit.screener.cols")!)).not.toContain("price");
  });

  it("an empty cell is a dash with the reason in its tooltip", async () => {
    st.cat = wide(catalog()); mount(); await ready();
    const cell = Array.from(table().querySelectorAll("tbody tr")[1].querySelectorAll("td"))[3];
    expect(cell.textContent).toBe("–"); expect(cell.getAttribute("title")).toMatch(/Loss-making/);
  });

  it("25 rows a page, and the pager moves through them", async () => {
    st.many = 25; st.total = 60; mount(); await ready();
    expect(table().querySelectorAll("tbody tr")).toHaveLength(25);
    expect(screen.getByText("1–25 of 60")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Next 25/ }));
    await waitFor(() => expect(last().offset).toBe(25));
  });

  it("each row links to its report", async () => {
    mount(); await ready();
    expect(screen.getByRole("link", { name: "Open the report of Alpha" }).getAttribute("href")).toBe("/stocks/AAA");
  });
});

describe("Your rules (file 04 §3, §4; task #75)", () => {
  it("+ Add a rule: the picker opens with its search focused, adds the rule on its better quarter, and its column joins the Your rules band", async () => {
    mount(); await ready();
    fireEvent.click(screen.getByRole("button", { name: "+ Add a rule" }));
    const dlg = await screen.findByRole("dialog", { name: "Add a rule" });
    expect(document.activeElement).toBe(within(dlg).getByRole("searchbox", { name: "Find a filter" }));
    expect(within(dlg).getAllByText(/Most companies: 5\.0% to 60\.0%/).length).toBeGreaterThan(0);
    fireEvent.click(within(dlg).getByRole("button", { name: "Add Dividend yield" }));
    await waitFor(() => expect(last().filters).toEqual({ dividend_yield: { min: 40 } }));   // higher is better: the top quarter
    expect(screen.queryByRole("dialog", { name: "Add a rule" })).toBeNull();
    await waitFor(() => expect(ruleHeads()).toEqual(["Dividend yield"]));
    expect(table().querySelector("thead tr.ssw-band th.rb")!.textContent).toBe("Your rules");
  });

  it("the picker: names first then meanings, Added for a rule already there, the plan line for a locked one, Esc closes and gives focus back", async () => {
    st.cat = catalog(true); mount(); await ready();
    const open = screen.getByRole("button", { name: "+ Add a rule" }); open.focus(); fireEvent.click(open);
    const dlg = await screen.findByRole("dialog", { name: "Add a rule" });
    fireEvent.change(within(dlg).getByRole("searchbox", { name: "Find a filter" }), { target: { value: "P/B" } });
    expect(within(dlg).getAllByRole("button", { name: "Part of Silver" }).length).toBeGreaterThan(0);
    fireEvent.change(within(dlg).getByRole("searchbox", { name: "Find a filter" }), { target: { value: "sector" } });
    expect(within(dlg).getByRole("note").textContent).toMatch(/Sector, index and company size/);
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.activeElement).toBe(open);
  });

  it("quick ranges: the better side first, a click sets the range, and the pressed one shows", async () => {
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 40 } } }), "market_cap", "desc")); await ready();
    const g = within(rulesPanel()).getByRole("group", { name: "Quick ranges for Return on equity" });
    expect(within(g).getAllByRole("button").map((b) => b.textContent)).toEqual(["Top 25%", "Above middle", "Below middle", "Lowest 25%"]);
    expect(within(g).getByRole("button", { name: "Top 25%" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(g).getByRole("button", { name: "Below middle" }));
    await waitFor(() => expect(last().filters).toEqual({ roe: { max: 20 } }));
  });

  it("each card says what it keeps, how many have no figure, and the middle of all companies; the funnel lists what is left after each rule", async () => {
    st.funnel = [{ key: "roe", before: 5813, after: 1612, missing: 1448 }];
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 40 } } }), "market_cap", "desc")); await ready();
    await waitFor(() => expect(within(rulesPanel()).getByText(/Keeps/).textContent).toMatch(/Keeps 1,612 of 5,813 · 1,448 have no figure · Middle of all companies 20\.0%/));
    expect(within(rulesPanel()).getByRole("list", { name: "What is left after each rule" }).textContent).toMatch(/5,813.*1,612/);
  });

  it("several rules at once: adding one never drops another; × removes only its own (task #75)", async () => {
    localStorage.setItem("finlit.screener.cols", JSON.stringify(["market_cap"]));
    mount(); await ready();
    await addRule("P/B");
    await addRule("Return on equity");
    await waitFor(() => expect(last().filters).toEqual({ pb: { max: 10 }, roe: { min: 40 } }));
    fireEvent.click(screen.getByRole("button", { name: "Remove the rule on P/B" }));
    await waitFor(() => expect(last().filters).toEqual({ roe: { min: 40 } }));
    expect(within(rulesPanel()).getByRole("group", { name: "Return on equity" })).toBeTruthy();
  });

  it("three rules at once, each with its own boxes; changing one never touches another's range (task #75)", async () => {
    mount(); await ready();
    await addRule("P/B"); await addRule("Return on equity"); await addRule("Dividend yield");
    const panel = rulesPanel();
    fireEvent.change(within(panel).getByLabelText("P/B to"), { target: { value: "3" } });
    fireEvent.change(within(panel).getByLabelText("Return on equity from"), { target: { value: "20" } });
    expect((within(panel).getByLabelText("P/B to") as HTMLInputElement).value).toBe("3");
    await waitFor(() => expect(last().filters).toEqual({ pb: { max: 3 }, roe: { min: 20 }, dividend_yield: { min: 40 } }));
  });

  it("a rule with no range yet is counted, stays, and Clear all resets it (task #75)", async () => {
    const c = catalog(); c.groups[0].metrics[2] = { ...c.groups[0].metrics[2], better: "none" }; st.cat = c;      // a figure with no better side starts open
    mount(); await ready();
    await addRule("Dividend yield");
    expect(within(rulesPanel()).getByRole("status").textContent).toMatch(/1 rule has no range yet/);
    expect(screen.getByRole("button", { name: /^Filters \(1\)/ })).toBeTruthy();
    expect(within(rulesPanel()).getByRole("group", { name: "Dividend yield" })).toBeTruthy();
    await waitFor(() => expect(heads()).toContain("Dividend yield"));                                    // its column is there already
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: "Clear all" }));
    expect(within(rulesPanel()).queryByRole("group", { name: "Dividend yield" })).toBeNull();
    expect(within(rulesPanel()).queryByRole("status")).toBeNull();
  });

  it("Now / 3Y / 5Y / 7Y on a rule card switches the column and the rule to that figure", async () => {
    localStorage.setItem("finlit.screener.cols", JSON.stringify(["market_cap"]));
    mount(); await ready();
    await addRule("P/B");
    await waitFor(() => expect(heads()).toEqual(["Company", "Market cap", "P/B"]));
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: "3Y avg" }));
    await waitFor(() => expect(heads()).toEqual(["Company", "Market cap", "P/B", "P/B, 3Y average"]));
    fireEvent.click(screen.getByRole("button", { name: "Remove the rule on P/B" }));
    await waitFor(() => expect(heads()).toEqual(["Company", "Market cap"]));
  });

  it("a chip above the table removes its rule; Clear all clears everything", async () => {
    mount("?s=" + encodeState({ ...norm({ ranges: { roe: { min: 40 }, pe: { max: 15 } } }), caps: ["Large"] }, "market_cap", "desc")); await ready();
    fireEvent.click(screen.getByRole("button", { name: /^Remove ROE above 40\.0%/ }));
    await waitFor(() => expect(last().filters).toEqual({ pe: { max: 15 } }));
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: "Clear all" }));
    await waitFor(() => expect(last().filters).toEqual({})); expect(last().cats!.cap).toEqual([]);
  });

  it("Clear all beside the active filters, once two or more are on: back to the normal screen (task #154)", async () => {
    mount(); await ready();
    const row = () => document.querySelector(".ssw-actv") as HTMLElement | null;
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: /^Large 204/ }));
    await waitFor(() => expect(row()).toBeTruthy());
    expect(within(row()!).queryByRole("button", { name: /^Clear all/ })).toBeNull();               // one filter: its own × clears it, no Clear all yet
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: /^Mid 386/ }));
    const clear = await within(row()!).findByRole("button", { name: "Clear all 2 filters" });       // the team's screenshot: Large cap and Mid cap
    expect(clear.textContent).toBe("Clear all");
    expect(row()!.lastElementChild).toBe(clear);                                                    // at the end of the chips
    fireEvent.click(clear);
    await waitFor(() => expect(last().cats!.cap).toEqual([]));
    expect(row()).toBeNull();                                                                       // no chips left: the normal screen
  });
  it("Clear all takes away rules, a custom ratio's filter (the ratio stays as a column) and the name search (task #154)", async () => {
    const cr = encodeRatios([{ id: "r1", num: "pe", den: "roe", show: "times", op: "gt", a: 1.5, name: "PE to ROE" }]);
    st.cat = catalog(false, "gold");
    mount("?s=" + encodeState({ ...norm({ ranges: { roe: { min: 40 } } }), caps: ["Large"] }, "market_cap", "desc") + "&cr=" + encodeURIComponent(cr)); await ready();
    fireEvent.change(screen.getByRole("searchbox", { name: "Search the results by name or symbol" }), { target: { value: "tata" } });
    const row = document.querySelector(".ssw-actv") as HTMLElement;
    fireEvent.click(await within(row).findByRole("button", { name: /^Clear all [0-9]+ filters$/ }));
    await waitFor(() => expect(last().filters).toEqual({})); expect(last().cats!.cap).toEqual([]);
    expect((screen.getByRole("searchbox", { name: "Search the results by name or symbol" }) as HTMLInputElement).value).toBe("");
    expect(screen.getByText("PE to ROE (column)")).toBeTruthy();                                    // the member's own ratio is kept, only its filter went
    expect(document.querySelector(".ssw-actv button.ssw-clear")).toBeNull();                        // a column is not a filter: no Clear all for it alone
  });

  it("when nothing passes, the page names the tightest rule and removes it on click", async () => {
    st.funnel = [{ key: "pe", before: 5813, after: 3000, missing: 0 }, { key: "roe", before: 3000, after: 0, missing: 0 }];
    mount("?s=" + encodeState(norm({ ranges: { pe: { max: 15 }, roe: { min: 90 } } }), "market_cap", "desc")); await ready();
    const box = (await screen.findByText(/is the tightest/)).closest(".ssw-zero") as HTMLElement;
    expect(box.textContent).toMatch(/Return on equity is the tightest/);
    st.funnel = undefined;
    fireEvent.click(within(box).getByRole("button", { name: "Remove Return on equity" }));
    await waitFor(() => expect(last().filters).toEqual({ pe: { max: 15 } }));
  });

  it("Type rules adds cards, and a line it cannot read gets a plain message", async () => {
    mount(); await ready();
    fireEvent.change(screen.getByLabelText("Type rules"), { target: { value: "pe < 20 and roe > 15" } });
    fireEvent.submit(screen.getByLabelText("Type rules").closest("form")!);
    await waitFor(() => expect(last().filters).toEqual({ pe: { max: 20 }, roe: { min: 15 } }));
    expect(within(rulesPanel()).getByRole("group", { name: "P/E" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Type rules"), { target: { value: "banana > 3" } });
    fireEvent.submit(screen.getByLabelText("Type rules").closest("form")!);
    expect((await screen.findAllByRole("alert")).length).toBeGreaterThan(0);
  });

  it("the size chips filter on the ₹ scale and say it", async () => {
    mount(); await ready();
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: /^Large 204/ }));
    await waitFor(() => expect(last().cats!.cap).toEqual(["Large"]));
    expect(within(rulesPanel()).getByText(/Large above ₹75,000 Cr · Mid ₹25,000–75,000 Cr · Small ₹10,000–25,000 Cr · Micro below ₹10,000 Cr/)).toBeTruthy();
  });
});

describe("the side panel (file 04 §6)", () => {
  it("a row opens the panel with your rules first, ✓ or ✗ against each; Esc-style close gives focus back to the row", async () => {
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 10 } } }), "market_cap", "desc")); await ready();
    fireEvent.click(table().querySelector("tbody tr td.stick")!);
    const panel = await screen.findByRole("complementary", { name: "Chart panel" });
    await waitFor(() => expect(within(panel).getByRole("table").textContent).toMatch(/Your rules first/));
    const roeRow = within(panel).getByRole("rowheader", { name: /Return on equity/ });
    await waitFor(() => expect(roeRow.textContent).toMatch(/✓/));
    fireEvent.click(within(panel).getByRole("button", { name: "Close panel" }));
    await waitFor(() => expect(document.activeElement?.getAttribute("data-sym")).toBe("AAA"));
  });
});

describe("The green and red colour note (task 73)", () => {
  const note = () => document.querySelector(".plain");
  const pick = (name: RegExp) => { if (!document.querySelector(".pl-colmenu")) fireEvent.click(screen.getByRole("button", { name: /^Columns/ })); fireEvent.click(within(document.querySelector(".pl-colmenu") as HTMLElement).getByRole("checkbox", { name })); };

  it("is not there on the standard columns, though their cells are coloured", async () => {
    st.many = 10; st.cat = wide(catalog()); mount(); await ready();
    expect(table().querySelector("td.tone-good, td.tone-bad")).toBeTruthy();
    expect(note()).toBeNull();
  });
  it("appears when a column beyond the standard set is added, names it and what is better, and goes when it is removed", async () => {
    st.many = 10; mount(); await ready();
    pick(/^Dividend yield$/);
    await waitFor(() => expect(note()).toBeTruthy());
    expect(note()!.textContent).toMatch(/best quarter of all listed companies on that column/); expect(note()!.textContent).toMatch(/Higher is better for Dividend yield/);
    pick(/^Dividend yield$/);
    await waitFor(() => expect(note()).toBeNull());
  });
  it("is not drawn for a column without quartiles", async () => {
    st.many = 10; const c = catalog(); c.groups[0].metrics[2] = { ...c.groups[0].metrics[2], stats: { ...STATS, p25: undefined, p75: undefined } }; st.cat = c;
    mount(); await ready(); pick(/^Dividend yield$/);
    await waitFor(() => expect(heads()).toContain("Dividend yield"));
    expect(note()).toBeNull();
  });
});

describe("One Industry filter (task 74; named Industry in task #64, from #192: its values are NSE's industries)", () => {
  const withSectors = () => { st.cat = { ...catalog(), sectors: [{ name: "Auto Ancillaries", n: 1 }, { name: "Capital Goods", n: 5 }, { name: "Chemicals", n: 7 }],
    industries: [{ name: "Auto Components", sector: "X", n: 3 }, { name: "Chemicals", sector: "Y", n: 2 }, { name: "Software", sector: "Z", n: 9 }, { name: "Cement", sector: "W", n: 4 }] }; };
  const lastCats = () => st.bodies.filter((b) => b.cats).slice(-1)[0]?.cats;
  const sectorBtn = () => within(rulesPanel()).getByRole("button", { name: /^Industry: / });

  it("there is one Industry filter and no separate Sector one, listing the industry options with their counts", async () => {
    withSectors(); mount(); await ready();
    expect(within(rulesPanel()).queryAllByRole("button", { name: /^Sector/ })).toHaveLength(0);
    fireEvent.click(sectorBtn());
    const items = Array.from(rulesPanel().querySelectorAll(".fgx-list li")).map((li) => (li.textContent || "").trim());
    expect(items).toHaveLength(4); expect(items.join("|")).toMatch(/Software.*9/); expect(items.join("|")).not.toMatch(/Capital Goods/);
  });
  it("ticking an option filters by it, shows a chip, counts on its button and is in the address", async () => {
    withSectors(); mount(); await ready();
    fireEvent.click(sectorBtn());
    fireEvent.click(within(rulesPanel().querySelector(".fgx-list") as HTMLElement).getByRole("checkbox", { name: /^Software/ }));
    await waitFor(() => expect(lastCats()?.industry).toEqual(["Software"]));
    expect(sectorBtn().textContent).toMatch(/1 picked/);
    expect(screen.getByRole("button", { name: "Remove Software" })).toBeTruthy();
    await waitFor(() => expect(JSON.parse(atob((new URLSearchParams((screen.getByTestId("loc").textContent || "").split("?")[1]).get("s") || "").replace(/-/g, "+").replace(/_/g, "/"))).in).toEqual(["Software"]));
  });
  it("a sector from an older link stays part of the one filter: open, ticked, counted, and unticking removes it", async () => {
    withSectors(); mount("?s=" + encodeState({ ...norm({}), sectors: ["Auto Ancillaries", "Capital Goods"] }, "market_cap", "desc")); await ready();
    await waitFor(() => expect(lastCats()?.sector).toEqual(["Auto Ancillaries", "Capital Goods"]));
    expect(sectorBtn().getAttribute("aria-expanded")).toBe("true"); expect(sectorBtn().textContent).toMatch(/2 picked/);
    fireEvent.click(within(rulesPanel().querySelector(".fgx-list") as HTMLElement).getByRole("checkbox", { name: /^Auto Ancillaries/ }));
    await waitFor(() => expect(lastCats()?.sector).toEqual(["Capital Goods"]));
  });
  it("the funnel names the step by its values: industry, not sector", async () => {
    withSectors(); st.funnel = [{ key: "industry", before: 5813, after: 9, missing: 0 }];
    mount("?s=" + encodeState({ ...norm({}), industries: ["Software"] }, "market_cap", "desc")); await ready();
    const f = await within(rulesPanel()).findByRole("list", { name: "What is left after each rule" });
    expect(f.textContent).toMatch(/after Industry/); expect(f.textContent).not.toMatch(/after Sector/);
  });
});

describe("helpers", () => {
  const cat = catalog(); const by = new Map(cat.groups.flatMap((g) => g.metrics.map((m) => [m.key, m] as const)));
  it("standard columns: the market cap only (task #145), else the older default set", () => {
    expect(standardColumns(cat)).toEqual(["market_cap"]); expect(standardColumns(wide(cat))).toEqual(STD); expect(standardColumns({ ...cat, standardColumns: undefined })).toEqual(defaultColumns(cat));
    expect(standardColumns(catalog(true))).toEqual(["market_cap"]); expect(standardColumns(undefined)).toEqual([]);
  });
  it("chip column follows the period and skips locked metrics", () => {
    const pb = by.get("pb")!;
    expect(chipColumn(pb, undefined, by)).toBe("pb"); expect(chipColumn(pb, "5y", by)).toBe("pb_avg_5y"); expect(chipColumn(pb, "nope", by)).toBe("pb");
    const locked = new Map(by); locked.set("pb_avg_5y", { ...by.get("pb_avg_5y")!, locked: true });
    expect(chipColumn(pb, "5y", locked)).toBeNull();
  });
  it("table columns: base first, then ranges and chips once each", () => {
    expect(tableColumns(["a", "b"], { c: { min: 1 }, a: { max: 2 } }, ["d", null, "c"], () => true)).toEqual(["a", "b", "c", "d"]);
    expect(tableColumns(["a"], { zz: { min: 1 } }, [], (k) => k !== "zz")).toEqual(["a"]);
  });
  it("empty-cell reasons", () => {
    expect(emptyReason("pe", true)).toMatch(/Loss-making/); expect(emptyReason("pe_avg_3y", true)).toMatch(/No 3-year history/); expect(emptyReason("pe", false)).toMatch(/No financial report/);
  });
  it("a new rule starts on its better quarter; a figure with no better side or a yes/no starts open", () => {
    expect(startRange(by.get("roe")!)).toEqual({ min: 40 }); expect(startRange(by.get("pe")!)).toEqual({ max: 10 });
    expect(startRange(by.get("price")!)).toEqual({}); expect(startRange(M("f", "Flag", { unit: "flag", better: "higher" }))).toEqual({});
  });
  it("quick ranges keep the plain order where no side is better", () => {
    expect(quickRanges(by.get("pe")!).map((q) => q.label)).toEqual(["Lowest 25%", "Below middle", "Above middle", "Top 25%"]);
    expect(quickRanges(by.get("price")!).map((q) => q.label)).toEqual(["Lowest 25%", "Below middle", "Above middle", "Top 25%"]);
    expect(quickRanges(M("x", "X", { stats: { ...STATS, p25: undefined } }))).toEqual([]);
  });
  it("a log scale puts the slider stops on the log of the figure", () => {
    const s = scaleOf({ ...STATS, p5: 10, p95: 100000, scale: "log" });
    expect(s.log).toBe(true); expect(Math.round(s.at(150))).toBe(1000); expect(s.toPos(1000)).toBe(150);
    expect(scaleOf({ ...STATS, scale: "linear" }).log).toBe(false);
  });
});

describe("colour rule helpers", () => {
  const roe = M("roe", "Return on equity", { unit: "%", better: "higher" }), pe = M("pe", "P/E", { better: "lower" }), price = M("price", "Share price", { unit: "Rs", better: "none" });
  const flag = M("f", "A flag", { unit: "flag", better: "higher" });
  it("a cell is green in the best quarter and red in the weakest, never for a flag, no direction, a gap or equal quarter lines", () => {
    expect(cellTone(roe, [10, 30], 35)).toBe("tone-good"); expect(cellTone(roe, [10, 30], 5)).toBe("tone-bad"); expect(cellTone(roe, [10, 30], 20)).toBe("");
    expect(cellTone(pe, [10, 30], 5)).toBe("tone-good"); expect(cellTone(pe, [10, 30], 40)).toBe("tone-bad");
    expect(cellTone(price, [10, 30], 40)).toBe(""); expect(cellTone(flag, [10, 30], 40)).toBe(""); expect(cellTone(roe, [10, 30], null)).toBe("");
    expect(cellTone(roe, [10, 10], 40)).toBe(""); expect(cellTone(roe, undefined, 40)).toBe(""); expect(cellTone(undefined, [10, 30], 40)).toBe("");
  });
  it("only a non-default column with a coloured cell is explained, each once", () => {
    const by = new Map([roe, pe, price].map((m) => [m.key, m] as const)), heat = { roe: [10, 30], pe: [10, 30], price: [10, 30] } as Record<string, [number, number]>;
    const rows = [{ v: { roe: 40, pe: 20, price: 1 } }, { v: { roe: 5, pe: 20, price: 2 } }];
    expect(colourColumns(["roe", "pe", "price", "roe"], [], by, heat, rows).map((m) => m.key)).toEqual(["roe"]);
    expect(colourColumns(["roe"], ["roe"], by, heat, rows)).toEqual([]); expect(colourColumns(["roe"], [], by, {}, rows)).toEqual([]);
  });
  it("the note names only the columns it explains, says which direction is better, and which companies the quarters come from", () => {
    expect(colourNote([roe])).toBe("Green cells are in the best quarter of the results shown for that column and red cells in the weakest quarter. Higher is better for Return on equity. Hover a column name for what it means.");
    expect(colourNote([roe], "all")).toMatch(/^Green cells are in the best quarter of all listed companies on that column/);
    expect(colourNote([pe, roe, M("pb", "P/B", { better: "lower" })])).toContain("Lower is better for P/E and P/B; higher is better for Return on equity.");
  });
});

describe("the address holds the whole screen", () => {
  it("Sector, Index, size, rating, rules and a model screen come back from the address", () => {
    const state = { ...norm({ ranges: { roe: { min: 15 } } }), sectors: ["Capital Goods"], industries: ["Software", "Auto Components"], indices: ["NIFTY 50"], caps: ["Large"], bands: ["Strong"], on: ["safe", "value"], mine: ["roe"] };
    expect(decodeState(encodeState(state, "market_cap", "desc")).state).toEqual(state);      // the screens that are on and the reader's own rules are kept apart (A-10)
    expect(toBody({ ...state, models: ["safe"] }, { key: "market_cap", dir: "desc" }, [], "", 0, 25).model_screens).toEqual(["safe"]);
    expect("model_screens" in toBody(norm({}), { key: "market_cap", dir: "desc" }, [], "", 0, 25)).toBe(false);
    expect(norm({ model: "safe" }).on).toEqual(["safe"]);                                      // an older link with one model screen still opens it
  });
  it("a link made by an older reader (sn and sx keys) still opens with its picks; a bad model id is dropped", () => {
    const raw = btoa(JSON.stringify({ sn: ["Software"], sx: ["NIFTY 50"], m: "<script>" })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    const s = decodeState(raw).state;
    expect(s.industries).toEqual(["Software"]); expect(s.indices).toEqual(["NIFTY 50"]); expect(s.model).toBeUndefined(); expect(s.on).toBeUndefined();
  });
});

describe("task #383: Show filters / Hide filters and the scroller, as on the Mutual Fund Screener", () => {
  it("the panel has Hide filters; hidden filters leave a vertical Show filters with the number of rules on, which brings the panel back", async () => {
    mount("?s=" + encodeState({ ...norm({ ranges: { roe: { min: 15 } } }), caps: ["Large"] }, "market_cap", "desc")); await ready();
    const work = () => document.querySelector(".ssw-work") as HTMLElement;
    const hide = within(rulesPanel()).getByRole("button", { name: "Hide filters" });
    expect(hide.className).toContain("ssw-hidef");
    expect(screen.queryByRole("button", { name: /^Show filters/ })).toBeNull();
    fireEvent.click(hide);
    await waitFor(() => expect(work().className).toContain("rules-min"));
    const show = screen.getByRole("button", { name: /^Show filters/ });
    expect(show.className).toContain("ssw-showf"); expect(show.getAttribute("aria-expanded")).toBe("false");
    expect(show.querySelector("b")?.textContent).toBe("2");                         // two filters on: ROE from 15% and Large cap
    expect(work().firstElementChild).toBe(show);                                   // the tab sits on the left of the results
    expect(document.querySelectorAll(".ssw-a").length).toBe(2);                    // hiding never drops a rule
    fireEvent.click(show);
    await waitFor(() => expect(work().className).not.toContain("rules-min"));
    expect(screen.queryByRole("button", { name: /^Show filters/ })).toBeNull();
  });
  it("the results table has the scroller (no controls={false}), and the wide-screen rules hide the full-width bar and the ×; the fund pages' files are not touched", () => {
    const page = readFileSync(join(process.cwd(), "src/pages/ScreenerPro.tsx"), "utf8"), css = readFileSync(join(process.cwd(), "src/styles/task383.css"), "utf8");
    expect(page).not.toMatch(/controls=\{false\}/);
    expect(page).toContain('import "../styles/task383.css"');
    expect(css).toMatch(/@media \(min-width: 1001px\) \{\s*\.wrap\.ssw \.ssw-rtoggle\.min \{ display: none; \}/);
    expect(css).toMatch(/\.wrap\.ssw \.ssw-work\.rules-min \{ grid-template-columns: 44px minmax\(0, 1fr\); gap: 16px; \}/);
    expect(css).toMatch(/\.wrap\.ssw \.ssw-rmin \{ display: none; \}/);
    expect(css.replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/\.mfs-|\.mf-list|\.etf-/);   // the Mutual Fund and ETF pages' classes are not touched
    for (const sel of css.replace(/\/\*[\s\S]*?\*\//g, "").match(/[^{}]+(?=\{)/g) ?? []) if (!sel.trim().startsWith("@media")) expect(sel.trim()).toMatch(/^\.wrap\.ssw /);
  });
});

describe("task #140: Your rules can be minimized", () => {
  it("the × in the panel hides it, the results use the full width, the bar above brings it back, and the rules stay on", async () => {
    mount("?caps=Large"); await ready();
    const work = () => document.querySelector(".ssw-work") as HTMLElement;
    expect(rulesPanel().className).toContain("open");
    expect(work().className).not.toContain("rules-min");
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: "Minimize filters" }));
    await waitFor(() => expect(work().className).toContain("rules-min"));
    const bar = screen.getByRole("button", { name: /^Filters/ });
    expect(bar.getAttribute("aria-expanded")).toBe("false"); expect(bar.className).toContain("min");
    expect(localStorage.getItem("finlit-screener-rules-min")).toBe("1");          // remembered on a wide screen
    expect(loc()).toContain("caps=Large");                                         // minimizing never drops a rule
    fireEvent.click(bar);
    await waitFor(() => expect(work().className).not.toContain("rules-min"));
    expect(localStorage.getItem("finlit-screener-rules-min")).toBeNull();
  });
  it("a reader who minimized it last time finds it minimized; the panel's Show button closes it too", async () => {
    localStorage.setItem("finlit-screener-rules-min", "1");
    mount(); await ready();
    expect((document.querySelector(".ssw-work") as HTMLElement).className).toContain("rules-min");
    fireEvent.click(screen.getByRole("button", { name: /^Filters/ }));
    await waitFor(() => expect(rulesPanel().className).toContain("open"));
    fireEvent.click(within(rulesPanel()).getByRole("button", { name: /^Show / }));
    await waitFor(() => expect((document.querySelector(".ssw-work") as HTMLElement).className).toContain("rules-min"));
  });
});

describe("task #140 (team note): the sliding bar beside Your rules, as on the advanced screeners", () => {
  it("resizes Your rules with the arrow keys, keeps the minimum width, hides the panel on Enter, and reopens at the last width", async () => {
    mount(); await ready();
    const work = () => document.querySelector(".ssw-work") as HTMLElement;
    const bar = screen.getByRole("separator", { name: /Resize the filters panel/ });
    expect(work().style.getPropertyValue("--side-w")).toBe("330px");
    fireEvent.keyDown(bar, { key: "ArrowRight" });
    await waitFor(() => expect(work().style.getPropertyValue("--side-w")).toBe("360px"));
    for (let i = 0; i < 8; i++) fireEvent.keyDown(screen.getByRole("separator", { name: /Resize the filters panel/ }), { key: "ArrowLeft" });
    await waitFor(() => expect(work().style.getPropertyValue("--side-w")).toBe("240px"));   // never narrower than the minimum
    fireEvent.keyDown(screen.getByRole("separator", { name: /Resize the filters panel/ }), { key: "Enter" });     // Enter or a double-click hides it, as on the advanced screeners
    await waitFor(() => expect(work().className).toContain("rules-min"));
    expect(screen.queryByRole("separator", { name: /Resize the filters panel/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Filters/ }));
    await waitFor(() => expect(work().className).not.toContain("rules-min"));
    expect(work().style.getPropertyValue("--side-w")).toBe("240px");                 // reopens at the last width it had
  });
});

describe("plan rules inside the Stock screener (task #64, 14 Nov N-2 and N-10)", () => {
  const tags = () => Array.from(document.querySelectorAll(".ssr-tier")).map((t) => t.textContent);
  it("N-2: Silver sees Custom ratio locked: one GOLD tag, the one line, See what Gold adds; no builder, no examples, no My ratios", async () => {
    mount(); await ready();
    openTab(/Custom ratio/);
    const sec = screen.getByRole("group", { name: "Custom ratio, comes with Gold and Platinum" });
    expect(within(sec).getByText("GOLD")).toBeTruthy();
    expect(sec.textContent).toContain("Divide one figure by another, such as cash by market cap or borrowings by market cap, and screen on the result. Custom ratios come with Gold and Platinum.");
    expect(within(sec).getByRole("link", { name: "See what Gold adds" }).getAttribute("href")).toBe("/plans#gold");
    expect(screen.queryByRole("button", { name: /\+ Build a ratio/ })).toBeNull();
    expect(sec.textContent).not.toMatch(/Examples|My ratios/);
    expect(screen.queryByRole("dialog", { name: "Build a custom ratio" })).toBeNull();
  });
  it("N-2: a page address holding a ratio opens on Silver with the ratio left out and the note; the rest of its rules still run", async () => {
    const cr = encodeRatios([{ id: "r1", num: "pe", den: "roe", show: "times", op: "gt", a: 1.5, name: "PE to ROE" }]);
    mount("?s=" + encodeState(norm({ ranges: { roe: { min: 15 } } }), "market_cap", "desc") + "&cr=" + encodeURIComponent(cr)); await ready();
    expect(screen.getByText("This screen uses a custom ratio, which comes with Gold and Platinum. The rest of its rules are applied.")).toBeTruthy();
    await waitFor(() => expect(last().filters).toMatchObject({ roe: { min: 15 } }));
    expect(st.bodies.every((b) => !b.ratios || b.ratios.length === 0)).toBe(true);               // never sent to the server, which would refuse it
    expect(screen.queryByText("PE to ROE (column)")).toBeNull();
    expect(loc()).toContain("cr=");                                                                // kept, not deleted: it comes back on Gold
  });
  it("N-10: no plan tag on the page for Silver or Gold except the locked Custom ratio section; screens and filters carry none", async () => {
    mount(); await ready();
    expect(tags()).toEqual(["GOLD"]);                                                             // only Custom ratio, locked
    expect(screen.queryByRole("tab", { name: /Silver screens/ })).toBeNull();
    openTab(/^Ready-made/); fireEvent.click(screen.getByRole("tab", { name: /More screens/ }));
    openTab(/^Your rules/); fireEvent.click(screen.getByRole("button", { name: "+ Add a rule" }));
    const dlg = await screen.findByRole("dialog", { name: "Add a rule" });
    expect(dlg.querySelector(".ssr-tier")).toBeNull();
    fireEvent.keyDown(dlg, { key: "Escape" });
    cleanup();
    st.cat = catalog(false, "gold");
    mount(); await ready();
    expect(tags()).toEqual([]);                                                                   // Gold: no tag at all
    const page = document.body.cloneNode(true) as HTMLElement;
    page.querySelector('nav[aria-label="Find stocks"]')?.remove();                              // the Find stocks tabs name each page's plan, as the mock-up does
    expect(page.textContent).not.toMatch(/SILVER|Silver screens/);
    fireEvent.click(screen.getByRole("button", { name: "+ Add a rule" }));
    expect((await screen.findByRole("dialog", { name: "Add a rule" })).textContent).not.toMatch(/SILVER|GOLD/);
  });
});


/** Task #259 (pack 03 §3, SHARED §1): Macro sector (12) · Sector (22) · Industry (59), linked, then Index. */
describe("Sector, industry and index: three linked lists (task #259)", () => {
  const withNse = () => ({ ...catalog(), sectors: [{ name: "Financial Services", n: 6 }, { name: "Industrials", n: 5 }],
    macros: [{ name: "Financial Services", n: 6 }, { name: "Industrials", n: 5 }],
    nseSectors: [{ name: "Financial Services", macro: "Financial Services", n: 6 }, { name: "Capital Goods", macro: "Industrials", n: 4 }, { name: "Construction", macro: "Industrials", n: 1 }],
    industries: [{ name: "Banks", sector: "Financial Services", nseSector: "Financial Services", n: 4 }, { name: "Finance", sector: "Financial Services", nseSector: "Financial Services", n: 2 },
      { name: "Electrical Equipment", sector: "Industrials", nseSector: "Capital Goods", n: 4 }, { name: "Construction", sector: "Industrials", nseSector: "Construction", n: 1 }],
    indices: [{ code: "NIFTY50", label: "NIFTY 50", n: 50 }] });
  const fold = (name: RegExp) => within(rulesPanel()).getByRole("button", { name });
  const options = (title: string) => Array.from(within(rulesPanel()).getByRole("group", { name: title }).querySelectorAll("li")).map((li) => (li.textContent || "").trim());
  it("the box lists Macro sector (All 2), Sector (All 3) and Industry (All 4), then Index", async () => {
    st.cat = withNse(); mount(); await ready();
    expect(screen.getByRole("heading", { name: "Sector, industry and index" })).toBeTruthy();
    const titles = Array.from(rulesPanel().querySelectorAll(".ssw-fold")).map((d) => (d as HTMLElement).dataset.facet);
    expect(titles.slice(0, 4)).toEqual(["macro", "nsector", "industry", "index"]);
    expect(fold(/^Macro sector: All 2$/)).toBeTruthy(); expect(fold(/^Sector: All 3$/)).toBeTruthy(); expect(fold(/^Industry: All 4$/)).toBeTruthy();
  });
  it("a macro sector narrows Sector and Industry, joins Your rules and the request, and is kept in the address", async () => {
    st.cat = withNse(); mount(); await ready();
    fireEvent.click(fold(/^Macro sector/));
    fireEvent.click(within(rulesPanel()).getByRole("checkbox", { name: /^Industrials/ }));
    await waitFor(() => expect(last().cats?.macro).toEqual(["Industrials"]));
    expect(screen.getByRole("button", { name: "Remove Macro sector: Industrials" })).toBeTruthy();
    fireEvent.click(fold(/^Sector/));
    expect(options("Sector").map((t) => t.replace(/\d+$/, ""))).toEqual(["Capital Goods", "Construction"]);       // only the sectors inside Industrials
    fireEvent.click(fold(/^Industry/));
    expect(options("Industry").map((t) => t.replace(/\d+$/, ""))).toEqual(["Electrical Equipment", "Construction"]);
    await waitFor(() => expect(decodeState(new URLSearchParams(loc().split("?")[1]).get("s")).state.macros).toEqual(["Industrials"]));
  });
  it("a sector narrows Industry; a choice that no longer fits is taken off with a short message", async () => {
    st.cat = withNse(); mount(); await ready();
    fireEvent.click(fold(/^Industry/));
    fireEvent.click(within(rulesPanel()).getByRole("checkbox", { name: /^Banks/ }));
    await waitFor(() => expect(last().cats?.industry).toEqual(["Banks"]));
    fireEvent.click(fold(/^Macro sector/));
    fireEvent.click(within(rulesPanel()).getByRole("checkbox", { name: /^Industrials/ }));
    expect(ui.toast).toHaveBeenCalledWith("Banks was taken off: not inside your other choice.");
    await waitFor(() => expect(last().cats).toMatchObject({ macro: ["Industrials"], industry: [] }));
    fireEvent.click(fold(/^Sector/));
    fireEvent.click(within(rulesPanel()).getByRole("checkbox", { name: /^Capital Goods/ }));
    await waitFor(() => expect(last().cats).toMatchObject({ macro: ["Industrials"], nsector: ["Capital Goods"] }));
    expect(options("Industry").map((t) => t.replace(/\d+$/, ""))).toEqual(["Electrical Equipment"]);
  });
  it("each option's count follows the other filters set (the server's facets), and the funnel names each level", async () => {
    st.cat = withNse(); st.facets = { macro: { "Financial Services": 2, Industrials: 1 }, nsector: { "Financial Services": 2, "Capital Goods": 1 }, industry: { Banks: 2, "Electrical Equipment": 1 } };
    st.funnel = [{ key: "macro", before: 5813, after: 3, missing: 0 }, { key: "nsector", before: 3, after: 2, missing: 0 }];
    mount("?s=" + encodeState({ ...norm({}), macros: ["Industrials"], nsectors: ["Capital Goods"] }, "market_cap", "desc")); await ready();
    await waitFor(() => expect(options("Macro sector")).toEqual(["Financial Services2", "Industrials1"]));
    fireEvent.click(fold(/^Industry/));
    expect(options("Industry")).toEqual(["Electrical Equipment1"]);
    expect(within(rulesPanel()).getByRole("list", { name: "What is left after each rule" }).textContent).toMatch(/after Macro sector.*after Sector/);
  });
  it("an older server without the lists keeps the one Industry list", async () => {
    st.cat = { ...withNse(), macros: undefined, nseSectors: undefined }; mount(); await ready();
    expect(within(rulesPanel()).queryByRole("button", { name: /^Macro sector/ })).toBeNull();
    expect(within(rulesPanel()).queryByRole("button", { name: /^Sector: / })).toBeNull();
    expect(fold(/^Industry: All 4$/)).toBeTruthy();
  });
});

describe("task #384: the three red boxes (filter panel scrollbar, divider button, results header row), stock screener only", () => {
  const css = readFileSync(join(__dirname, "../styles/task384.css"), "utf8");
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, "");
  it("is loaded by the page, after task #383's styles, and touches no other page", () => {
    const src = readFileSync(join(__dirname, "ScreenerPro.tsx"), "utf8");
    expect(src.indexOf('import "../styles/task384.css"')).toBeGreaterThan(src.indexOf('import "../styles/task383.css"'));
    const selectors = rules.replace(/@media[^{]+\{/g, "").split("}").map((b) => b.split("{")[0].trim()).filter(Boolean);
    expect(selectors.length).toBeGreaterThan(3);
    for (const s of selectors) for (const one of s.split(",")) expect(one.trim().startsWith(".wrap.ssw "), one).toBe(true);
  });
  it("box 1: the filter panel scrolls with the thin bar in the theme's colours, kept inside the card", () => {
    expect(rules).toMatch(/\.wrap\.ssw \.ssw-rules \{[^}]*scrollbar-width: thin;[^}]*scrollbar-color: var\(--border-strong\) transparent;[^}]*scrollbar-gutter: stable;/);
  });
  it("box 2: the divider's own arrow button is gone on a wide screen; the divider still resizes and hides", () => {
    expect(rules).toMatch(/@media \(min-width: 1001px\) \{ \.wrap\.ssw \.ssw-work > \.scr-split \.scr-split-btn \{ display: none; \} \}/);
    expect(rules).not.toMatch(/\.scr-split \{[^}]*display: none/);
  });
  it("box 3: Save screen and Tell me are 8px apart, and the enlarge arrow is 40px on their line, 8px after them", async () => {
    expect(rules).toMatch(/\.wrap\.ssw \.ssw-pop \{[^}]*display: inline-flex;[^}]*gap: 8px;/);
    expect(rules).toMatch(/\.ssw-rhd \{ padding-right: 48px !important; \}/);
    expect(rules).toMatch(/\.cz-btn\.cz-at-box \{ width: 40px; height: 40px; top: calc\(var\(--cz-dt, 0px\) \+ 17px\); right: calc\(var\(--cz-dr, 0px\) \+ 18px\); \}/);
    mount(""); await ready();
    const pop = document.querySelector(".ssw-res .ssw-rhd .ssw-acts .ssw-pop") as HTMLElement;
    // task #500: Save screen now sits in its box with the (i); the two buttons are otherwise unchanged
    expect([...pop.querySelectorAll(":scope > button, :scope > .ssw-savebx > button.btn")].map((b) => b.textContent)).toEqual(["Save screen", "Tell me when a company joins"]);
  });
});

describe("task #500: an (i) in the Save screen box says what Save screen does (the filters are saved)", () => {
  const css = readFileSync(join(__dirname, "../styles/task500.css"), "utf8");
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const box = () => document.querySelector(".ssw-res .ssw-rhd .ssw-acts .ssw-pop > .ssw-savebx") as HTMLElement;
  const mountTip = () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/screener"]}><InfoProvider><ScreenerPro /></InfoProvider></MemoryRouter></QueryClientProvider>);
  };
  const tipText = () => { const p = document.querySelector(".pop[role=tooltip]") as HTMLElement; return p.hidden ? "" : p.textContent || ""; };

  it("point 1: the (i) is the site's usual (i) and sits in the same box as Save screen; Tell me when a company joins has none", async () => {
    mount(""); await ready();
    expect(box()).toBeTruthy();
    expect(within(box()).getByRole("button", { name: "Save screen" })).toBeTruthy();
    const i = within(box()).getByRole("button", { name: "What is Save screen?" });
    expect(i.className).toBe("info"); expect(i.textContent).toBe("i");
    expect(box().contains(screen.getByRole("button", { name: "Tell me when a company joins" }))).toBe(false);
    expect(screen.getAllByRole("button", { name: /^What is Save screen\?$/ })).toHaveLength(1);
  });
  it("point 4: with no rule on, Save screen waits (greyed) but its (i) still opens; with a rule on both work", async () => {
    mountTip(); await ready();
    expect((within(box()).getByRole("button", { name: "Save screen" }) as HTMLButtonElement).disabled).toBe(true);
    const i = within(box()).getByRole("button", { name: "What is Save screen?" }) as HTMLButtonElement;
    expect(i.disabled).toBe(false);
    act(() => { fireEvent.focus(i); });
    expect(tipText()).toMatch(/^Save screen/);
    act(() => { fireEvent.blur(i); });
    await addRule("Return on equity");
    expect((within(box()).getByRole("button", { name: "Save screen" }) as HTMLButtonElement).disabled).toBe(false);
  });
  it("points 2 and 3: keyboard focus opens it; it says the filters are saved, what else, where, how to open it again and the plan's limit", async () => {
    mountTip(); await ready();
    const i = within(box()).getByRole("button", { name: "What is Save screen?" });
    act(() => { fireEvent.focus(i); });
    const t = tipText();
    expect(t).toMatch(/Saves your filters under a name, so you can open them again\./);                      // task #509: shorter, with bold labels
    expect(t).toMatch(/Saved: your rules, the ready-made screens that are on, the sort and the columns\./);
    expect(t).toMatch(/Not saved: the name search and custom ratios\./);
    expect(t).toMatch(/in this browser \(sign in to keep it on any device\)/);              // a visitor: lib/screens keeps it in the browser
    expect(t).toMatch(/Open again: Ready-made tab, then My screens\./);
    expect(t).toMatch(/up to 5 screens\./);                                                  // limitsFor(plan).screens (5 in this test's mock), never typed
    expect([...document.querySelectorAll(".pop .pop-lines strong.pop-k")].map((b) => b.textContent)).toEqual(["Saved:", "Not saved:", "Open again:", "Kept:"]);
    expect(t).not.toMatch(/\b(buy|sell|hold|target|best|recommend)/i);
  });
  it("standing rule: a signed-in member reads that it is kept with the account", async () => {
    admin.user = { id: "u1" };
    mountTip(); await ready();
    act(() => { fireEvent.focus(within(box()).getByRole("button", { name: "What is Save screen?" })); });
    expect(tipText()).toMatch(/Kept: with your account, on any device;/);
  });
  it("the CSS is the Stock screener's only, uses no raw colour, and is loaded after task #384's", () => {
    const src = readFileSync(join(__dirname, "ScreenerPro.tsx"), "utf8");
    expect(src.indexOf('import "../styles/task500.css"')).toBeGreaterThan(src.indexOf('import "../styles/task384.css"'));
    const selectors = rules.split("}").map((b) => b.split("{")[0].trim()).filter(Boolean);
    expect(selectors.length).toBe(4);
    for (const s of selectors) for (const one of s.split(",")) expect(one.trim().startsWith(".wrap.ssw .ssw-savebx"), one).toBe(true);
    expect(rules).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i);
    expect(rules).toMatch(/\.ssw-savebx > \.btn \{ padding-right: 40px; \}/);
    expect(rules).toMatch(/\.ssw-savebx > \.info \{ position: absolute; top: 50%; right: 12px; transform: translateY\(-50%\); \}/);
  });
});

describe("task #660 (F1): on a phone the first company comes on the first screen", () => {
  const phone = () => { window.matchMedia = ((q: string) => ({ matches: /max-width: (720|1000)px/.test(q), media: q, addEventListener() {}, removeEventListener() {} })) as never; };
  const bar = () => screen.getByRole("group", { name: "Filter, sort and columns" });
  const sheet = () => document.getElementById("ssw-rules") as HTMLElement;
  it("shows the name, the price and the day's change of each company, and a tap opens its report", async () => {
    phone(); mount();
    const a = await screen.findByRole("link", { name: /^Alpha/ });
    expect(a.getAttribute("href")).toBe("/stocks/AAA");
    expect(a.textContent).toContain("₹12.00"); expect(a.textContent).toContain("▲ +1.50%"); expect(a.textContent).toContain("Market cap");
    expect(screen.getByRole("link", { name: /^Beta/ }).textContent).toContain("▼ −0.40%");
    expect(table()).toBeNull();
    expect(last().columns).toEqual(expect.arrayContaining(["price", "ret_1d"]));
  });
  it("opens one sheet from Filters, Sort and Columns, whose button says how many companies are left", async () => {
    phone(); mount(); await screen.findByRole("link", { name: /^Alpha/ });
    expect(sheet().className).not.toContain(" open");
    fireEvent.click(within(bar()).getByRole("button", { name: "Sort" }));
    expect(sheet().className).toContain(" open");
    fireEvent.click(within(sheet()).getByRole("button", { name: "Day's change" }));
    await waitFor(() => expect(last().sort).toEqual({ key: "ret_1d", dir: "desc" }));
    fireEvent.click(within(sheet()).getByRole("button", { name: "Columns" }));
    expect(within(sheet()).getByRole("checkbox", { name: "Share price" })).toBeTruthy();
    fireEvent.click(within(sheet()).getByRole("button", { name: "Filters" }));
    expect(within(sheet()).getByRole("searchbox", { name: "Search the results by name or symbol" })).toBeTruthy();
    fireEvent.click(within(sheet()).getByRole("button", { name: "Show 2 companies" }));
    expect(sheet().className).not.toContain(" open");
    fireEvent.click(within(bar()).getByRole("button", { name: "Filters" })); fireEvent.keyDown(document, { key: "Escape" });
    expect(sheet().className).not.toContain(" open");
  });
  it("keeps Save, the messages, the accounting checks and the other screeners, under the list", async () => {
    phone(); mount(); await screen.findByRole("link", { name: /^Alpha/ });
    const list = screen.getByRole("list", { name: "Companies" });
    for (const el of [screen.getByRole("button", { name: "Save screen" }), screen.getByRole("button", { name: /Tell me when a company joins/ }), screen.getByRole("navigation", { name: "Screeners" })])
      expect(list.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});
