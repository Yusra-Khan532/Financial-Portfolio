// @vitest-environment jsdom
// The Advanced stock screener (FinLit Prism only, Gold) in a DOM: columns, filters, quick views, sorting, CSV, and the upgrade page for every other plan.
import { cleanup, fireEvent, render, screen, waitFor, within, configure } from "@testing-library/react";
configure({ asyncUtilTimeout: 8000 });
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Row } from "../lib/screener";

const st = vi.hoisted(() => ({ plan: "gold" as "basic" | "silver" | "gold", rows: [] as unknown[], cover: null as unknown, upgrade: vi.fn(), toast: vi.fn(), loads: 0 }));
vi.mock("../lib/screener", async (orig) => ({ ...(await orig<typeof import("../lib/screener")>()), useUniverse: () => { st.loads++; return { data: { rows: st.rows, sample: true, asOf: "2026-10-26", prism: st.cover }, isLoading: false, isError: false }; } }));
const admin = vi.hoisted(() => ({ on: true }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ isAdmin: admin.on }) }));
vi.mock("../lib/ui", () => ({
  useUI: () => ({ has: (t: string) => ({ basic: 0, silver: 1, gold: 2, mfetf: 1, equity: 1, combined: 1, platinum: 2 })[st.plan] >= ({ basic: 0, silver: 1, gold: 2, mfetf: 1, equity: 1, combined: 1, platinum: 2 } as Record<string, number>)[t], upgrade: st.upgrade, toast: st.toast }),
  TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" } },
}));
import { AdvancedScoreScreener } from "./AdvancedScoreScreener";
import { watch } from "../lib/watchlist";

const NSE: Record<string, [string, string]> = { Banks: ["Financial Services", "Banks"], IT: ["Information Technology", "IT - Software"], Auto: ["Automobile and Auto Components", "Automobiles"] };
const mk = (symbol: string, sector: string | null, cap: number | null, o: Partial<Row> = {}): Row => ({
  symbol, name: symbol + " Limited", sector, nse_sector: sector ? NSE[sector]?.[0] ?? null : null, nse_industry: sector ? NSE[sector]?.[1] ?? null : null, overall: 80, band: null, pillar_quality: 80, pillar_growth: 80, pillar_profitability: 80, pillar_balance: 80, pillar_technical: 80,
  price: cap == null ? null : 100, market_cap: cap, pe: null, pb: null, roe: null, roce: null, dividend_yield: null, debt_to_equity: null, sales_cagr: null, profit_cagr: null,
  operating_margin: null, change_pct: null, return_1m: null, return_1y: null, scored: true, ...o,
});
/** A rated company. The server's own technical words are deliberately the model's ("Buy", "Hold"): the page must not show them. */
const pz = (final: number | null, label: string, o: Partial<Row> = {}): Partial<Row> => ({
  prism_state: "stored", prism_final: final, prism_label: label, prism_status: final == null ? "NOT RATED" : "RATED", prism_at: "2026-10-27",
  prism_fundamental: final, prism_valuation: final == null ? null : 50, prism_quality: final == null ? null : 70, prism_risk: final == null ? null : 60,
  prism_st: final == null ? null : "Buy", prism_lt: final == null ? null : "Hold", prism_st_score: final == null ? null : 22, prism_lt_score: final == null ? null : -4, ...o,
});
const DATA: Row[] = [
  mk("AAA", "Banks", 9000, pz(85, "STRONG", { prism_valuation: 55, prism_risk: 70, prism_st_score: 55, prism_lt_score: 30 })),
  mk("BBB", "Banks", 8000, pz(66, "HEALTHY", { prism_valuation: 40, prism_st_score: 5, prism_lt_score: -35 })),
  mk("CCC", "IT", 7000, pz(55, "AVERAGE")),
  mk("DDD", "IT", 6000, { prism_state: "stored", prism_final: null, prism_label: "NOT RATED", prism_status: "NOT RATED" }),
  mk("EEE", "Auto", 5000, { prism_state: "none" }),
  mk("FFF", "Auto", 4000, pz(30, "POOR", { prism_status: "PROVISIONAL" })),
];
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const Where = () => { const l = useLocation(); return <output data-testid="loc">{l.pathname + l.search}</output>; };
// task #659 (fault 15): the bare address opens Top rated's first list at once (it no longer reads the whole market first), so the whole-market table is ?all=1
const open = (qs = "") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener" + (qs ? qs + "&all=1" : "?all=1")]}><Routes><Route path="/advanced-score-screener" element={<AdvancedScoreScreener />} /><Route path="*" element={<div>elsewhere</div>} /></Routes><Where /></MemoryRouter></QueryClientProvider>);
const loc = () => screen.getByTestId("loc").textContent || "";
// task #504: the rank shares the first column with the tick box, and the header has a second band row, so the company is read from its own cell
const symbols = () => [...screen.getByRole("table").querySelectorAll("tbody tr")].map((r) => r.querySelector("td.stick b")?.textContent).filter(Boolean);
const rowOf = (s: string) => screen.getByRole("checkbox", { name: `Select ${s}` }).closest("tr")!;
const heads = () => within(screen.getByRole("table")).getAllByRole("columnheader").map((h) => h.textContent?.replace(/[▲▼▾]/g, "").trim());
const forbidden = /\b(buy|sell|hold|reduce|avoid|accumulate)\b/;

beforeEach(() => { st.plan = "gold"; st.rows = DATA; st.cover = { rated: 3, provisional: 1, not_rated: 1, stored: 5, total: 6, as_of: "2026-10-27", per_night: 30 }; st.loads = 0; localStorage.clear(); watch.reset(); st.upgrade.mockReset(); st.toast.mockReset(); });
afterEach(cleanup);

describe("Advanced stock screener (Gold)", () => {
  it("ticking a filter updates the rows and the count beside Columns and Sort by itself, and Clear all restores them", async () => {
    open();
    expect(screen.queryByLabelText("Summary")).toBeNull();                         // the five stat boxes are gone (task #64, V-2)
    const count = () => document.querySelector(".hf-count")!.textContent;   // the shared header-row layout (#257): the count sits on the results card with Columns and Sort
    expect(count()).toBe("6 companies · No filters applied");   // task #504 (S10): the count line says it; no second line
    fireEvent.click(screen.getByRole("button", { name: "Macro sector" }));
    fireEvent.click(within(screen.getByRole("dialog", { name: /^Macro sector/ })).getByRole("checkbox", { name: /^Financial Services/ }));
    await waitFor(() => expect(symbols()).toEqual(["AAA", "BBB"]));
    expect(screen.getByRole("button", { name: "Macro sector, 1 on" })).toBeTruthy();
    expect(count()).toBe("2 companies match these filters");
    expect(screen.queryByText(/not rated yet\./)).toBeNull(); expect(screen.queryByLabelText("Sector mix of the result")).toBeNull();     // N-33: no ring, no sector box
    expect(loc()).toContain("macro=Financial+Services");
    expect(screen.getByRole("button", { name: "Remove filter Macro sector: Financial Services" })).toBeTruthy();
    fireEvent.click(within(screen.getByLabelText("Active filters")).getByRole("button", { name: "Clear all" }));
    await waitFor(() => expect(count()).toBe("6 companies · No filters applied"));
    expect(document.querySelector(".hf-empty")).toBeNull();
  });

  it("task #258 SPEC §1: no left panel; the filters sit in one header row in the pack's order, and the table takes the full width", () => {
    open();
    expect(document.querySelector("aside.scr-side, .sx-fbtn, .scr-split")).toBeNull();
    expect(document.querySelector(".scr.hf-full")).toBeTruthy();
    const row = screen.getByRole("toolbar", { name: "Filters" });
    expect([...row.querySelectorAll(".fx-btn")].map((b) => b.querySelector(".fx-l")!.firstChild!.textContent)).toEqual(["Market cap", "Macro sector", "Sector", "Industry", "Prism scores", "Technical view", "52-week high"]);
    expect(screen.queryByRole("button", { name: /Macro sector & industr/ })).toBeNull();
  });

  it("task #258 SPEC §1: Market cap lists each size with its ₹ range and count; the address keeps ?size=", async () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: "Market cap" }));
    const d = within(screen.getByRole("dialog", { name: "Market cap" }));
    expect(d.getByRole("checkbox", { name: /^Micro cap\s*Below ₹10,000 Cr\s*6$/ })).toBeTruthy();   // task #262: the fixture's companies are all below ₹10,000 Cr
    fireEvent.click(d.getByRole("checkbox", { name: /^Micro cap/ }));
    await waitFor(() => expect(loc()).toContain("size=micro"));
    expect(symbols()).toHaveLength(6);
  });

  it("task #262: an old link's ?cap=Small reads Micro, with the one-time note under the filters", async () => {
    open("?cap=Small");
    expect(screen.getByText(/Company sizes changed on 20 Nov 2026: your Small filter now reads Micro\./)).toBeTruthy();
    await waitFor(() => expect(symbols()).toHaveLength(6));
    fireEvent.click(screen.getByRole("button", { name: /^Market cap/ }));
    expect((within(screen.getByRole("dialog", { name: "Market cap" })).getByRole("checkbox", { name: /^Micro cap/ }) as HTMLInputElement).checked).toBe(true);
  });

  it("task #258 SPEC §1: the three lists are linked; a pick that no longer fits is taken off and the page says so", async () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: "Industry" }));
    let d = within(screen.getByRole("dialog", { name: /^Industry · All 59/ }));
    expect(d.getAllByRole("checkbox")).toHaveLength(59);
    fireEvent.change(d.getByRole("searchbox", { name: "Find an industry" }), { target: { value: "bank" } });
    fireEvent.click(d.getByRole("checkbox", { name: /^Banks\s*2$/ }));
    await waitFor(() => expect(symbols()).toEqual(["AAA", "BBB"]));
    fireEvent.click(screen.getByRole("button", { name: "Macro sector" }));
    d = within(screen.getByRole("dialog", { name: /^Macro sector · All 12/ }));
    fireEvent.click(d.getByRole("checkbox", { name: /^Information Technology/ }));
    await waitFor(() => expect(symbols()).toEqual(["CCC", "DDD"]));
    expect(d.getByRole("status").textContent).toMatch("Banks was taken off: not inside your other choice.");
    fireEvent.click(screen.getByRole("button", { name: "Sector" }));
    expect(within(screen.getByRole("dialog", { name: /^Sector · 1 of 22/ })).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Information Technology2"]);
  });

  it("task #258 SPEC §4: the line under the name is the NSE industry and the size, with macro sector › sector › industry on hover", () => {
    open();
    // task #504 (file 45, S6): line 2 is "Name · Industry" on one line; the size bucket left this cell; the full path stays on hover and for screen readers
    const line = rowOf("AAA").querySelector(".sxp-sub")!;
    expect(line.firstChild!.textContent).toMatch(/ · Banks$/);
    expect(line.textContent).not.toMatch(/cap/);
    expect(line.getAttribute("title")).toMatch(/\(Financial Services › Financial Services › Banks\)$/);
    // task #542 item 54: the one score badge, the number then the word, coloured by its band
    expect(rowOf("AAA").querySelector(".sbx[data-band='hi'] .sbx-w")!.textContent).toBe("Strong");
    expect(rowOf("BBB").querySelector(".sbx[data-band='hi'] .sbx-w")!.textContent).toBe("Healthy");
  });

  it("the results table has the enlarge arrow (task #44), and the enlarged dialog holds the same table", async () => {
    open();
    const arrow = await screen.findByRole("button", { name: /Enlarge table: Score screener results/ });
    fireEvent.click(arrow);
    const dlg = await screen.findByRole("dialog", { name: "Score screener results" });
    expect(within(dlg).getAllByRole("columnheader").length).toBeGreaterThan(5);
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Score screener results" })).toBeNull());
  });

  it("shows the Prism Fundamental score with its word, the four parts and the two technical views in the site's words, and nothing of the FinLit IQ", () => {
    open();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Advanced stock screener");
    const h = heads().map((x) => x?.replace(/\s*from the 4 pillars →$/, ""));
    expect(heads()).toContain("Prism Fundamental from the 4 pillars →");   // task #555 (A4): the line under it
    // task #64, V-7; #504 S7: one-line headings; task #555 (A4): the total is "Prism Fundamental"
    expect(h).toEqual(expect.arrayContaining(["Prism Fundamental", "Growth", "Valuation", "Quality", "Safety index", "Short term", "Long term"]));
    expect(screen.getByRole("button", { name: /^Sort by Growth & Profitability/ })).toBeTruthy();   // the full name stays the button's name
    expect(h.join("|").replace(/\bGrowth\b/, "").replace("Prism Fundamental", "")).not.toMatch(/Overall|Growth|Profit|Balance|Fundamental|^Technical$|Sector/);
    const r = rowOf("AAA").textContent!;
    // task #555 (A6): a trend shows its label only (the reading is in the tooltip)
    expect(r).toMatch(/85\s*Strong/); expect(r).toMatch(/▲\s*Strong uptrend/); expect(r).toMatch(/▲\s*Uptrend/); expect(r).not.toMatch(/\+55|\+30/);
    expect(rowOf("BBB").textContent).toMatch(/►\s*Sideways/); expect(rowOf("BBB").textContent).toMatch(/▼\s*Downtrend/);
    expect(rowOf("FFF").textContent).toMatch(/30\s*PoorProvisional/);
    expect(document.body.textContent?.toLowerCase()).not.toMatch(forbidden);   // the model's own "Buy" / "Hold" never reach the screen
    expect(screen.queryByRole("group", { name: "Growth & Profitability score" })).toBeNull();
    // task #504 (file 45, S17): FinLit Prism is one band over the score, the four parts and the two technical views (was a separate "Technical views" band)
    const cols = [...document.querySelectorAll("thead tr:not(.gh) th")];
    const under = (label: string) => { let at = 0; for (const th of document.querySelectorAll(".gh.tg-row th")) { const n = Number(th.getAttribute("colspan") || 1); if (th.textContent?.startsWith(label)) return cols.slice(at, at + n).map((c) => c.textContent?.replace(/[▲▼▾]/g, "").trim()); at += n; } return []; };
    expect(under("FinLit Prism")).toEqual(["Prism Fundamental from the 4 pillars →", "Growth", "Valuation", "Quality", "Safety index", "Short term", "Long term"]);
    expect(under("Technical views")).toEqual([]);
  });

  it("no coverage note or bar above the table (V-2): How FinLit Prism works says how many are rated; a company without a rating says why, with a Rate now link", () => {
    open();
    expect(document.querySelector(".pzs-cover, .pzs-bar")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: /How FinLit Prism works/ })[0]);
    expect(screen.getByRole("dialog", { name: "How FinLit Prism works" }).textContent).toMatch(/Prism has rated 4 of 6 companies \(67%\)/);
    fireEvent.keyDown(document, { key: "Escape" });
    const e = rowOf("EEE");
    expect(e.textContent).toMatch(/Not rated yet/);
    expect(within(e).getByRole("link", { name: "Rate EEE with Prism now" }).getAttribute("href")).toBe("/prism/EEE");
    const d = rowOf("DDD");
    expect(d.textContent).toMatch(/Not rated/); expect(d.textContent).not.toMatch(/Rate now/);
  });

  const prismPanel = () => { fireEvent.click(screen.getByRole("button", { name: /^Prism scores/ })); return within(screen.getByRole("dialog", { name: "Prism scores" })); };

  it("SPEC §3: the Prism Fundamental score panel filters by the rating words (with counts, zero greyed) and writes them to the address", async () => {
    open();
    const p = prismPanel(), rating = within(p.getByRole("group", { name: "Prism Fundamental" }));
    expect(rating.getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Strong1", "Healthy1", "Average1", "Weak0", "Poor1", "Not rated2"]);
    expect((rating.getByRole("checkbox", { name: /^Weak/ }) as HTMLInputElement).disabled).toBe(true);
    fireEvent.click(rating.getByRole("checkbox", { name: /^Strong/ })); fireEvent.click(rating.getByRole("checkbox", { name: /^Healthy/ }));
    await waitFor(() => expect(symbols()).toEqual(["AAA", "BBB"]));
    expect(loc()).toBe("/advanced-score-screener?pl=strong%2Chealthy");
    expect(screen.getByRole("button", { name: "Prism scores, 2 on" })).toBeTruthy();
    expect(p.getByText("2 on")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remove filter Prism Fundamental: Strong, Healthy" }));
    await waitFor(() => expect(symbols()).toHaveLength(6));
  });

  it("SPEC §3: a from-to range for Prism and each part; a missing value never passes; an empty box is no limit and a typed value is held to 0-100", async () => {
    open();
    const p = prismPanel();
    expect(p.getAllByRole("group").map((g) => g.getAttribute("aria-label")).filter((n) => n?.endsWith("score range"))).toEqual(["Prism Fundamental score range", "Growth & Profitability score range", "Valuation score range", "Quality score range", "Safety index score range"]);
    expect(p.getByRole("group", { name: "Safety index score range" }).textContent).toMatch(/high = low risk/);
    fireEvent.change(p.getByLabelText("Valuation from"), { target: { value: "50" } });
    fireEvent.change(p.getByLabelText("Safety index from"), { target: { value: "65" } });
    await waitFor(() => expect(symbols()).toEqual(["AAA"]));
    expect(loc()).toBe("/advanced-score-screener?zvmin=50&zrmin=65");
    expect(screen.getByRole("button", { name: "Remove filter Prism Valuation: Average, Healthy, Strong" })).toBeTruthy();   // band names, never the cut-off (14 Nov N-31)
    fireEvent.change(p.getByLabelText("Quality to"), { target: { value: "150" } });
    expect((p.getByLabelText("Quality to") as HTMLInputElement).value).toBe("100");
    fireEvent.change(p.getByLabelText("Prism Fundamental from"), { target: { value: "70" } });
    await waitFor(() => expect(loc()).toContain("zmin=70"));
    expect(symbols()).not.toContain("EEE");   // EEE is not rated: a blank never counts as a pass
    fireEvent.click(p.getByRole("button", { name: "Clear score filters" }));
    await waitFor(() => expect(symbols()).toHaveLength(6));
    expect(p.getByText("Counts are for this list")).toBeTruthy();
  });

  it("SPEC §3: the technical views in five words, each with its count", async () => {
    open();
    const p = prismPanel(), st = within(p.getByRole("group", { name: "Short term technical view" }));
    expect(st.getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Strong uptrend1", "Uptrend2", "Sideways1", "Downtrend0", "Strong downtrend0"]);
    fireEvent.click(st.getByRole("checkbox", { name: /^Uptrend/ }));
    await waitFor(() => expect(symbols()).toEqual(["CCC", "FFF"]));
    expect(loc()).toBe("/advanced-score-screener?st5=u");
    expect(screen.getByRole("button", { name: "Remove filter Short term: Uptrend" })).toBeTruthy();
  });

  it("the header row's Technical view keeps the old panel's bands (Uptrend, Sideways, Downtrend) for each view", async () => {
    open();
    fireEvent.click(screen.getByRole("button", { name: "Technical view" }));
    const d = within(screen.getByRole("dialog", { name: "Technical view" }));
    const st = within(d.getByRole("group", { name: "Short-term technical view" })), lt = within(d.getByRole("group", { name: "Long-term technical view" }));
    expect(st.getAllByRole("button").map((b) => b.textContent)).toEqual(["Uptrend", "Sideways", "Downtrend"]);   // the band name only (14 Nov N-31)
    fireEvent.click(st.getByRole("button", { name: "Uptrend" }));
    await waitFor(() => expect(symbols()).toEqual(["AAA", "CCC", "FFF"]));    // +55, +22, +22 are Positive; BBB +5 is Neutral; unrated have no score
    expect(loc()).toBe("/advanced-score-screener?st=pos");
    fireEvent.click(lt.getByRole("button", { name: "Downtrend" }));
    await waitFor(() => expect(symbols()).toEqual([]));                       // Positive short term and Negative long term: nobody here
    expect(screen.getByRole("button", { name: "Remove filter Long-term technical: Downtrend" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remove filter Short-term technical: Uptrend" }));
    await waitFor(() => expect(symbols()).toEqual(["BBB"]));
  });

  it("the four Prism views are server screens in the strip (14 Nov N-35): no second list of them in the filter panel, and an old quick-view link still filters", () => {
    open();
    expect(screen.queryByRole("group", { name: "Quick views built from the Prism parts" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Prism strong and lower risk" })).toBeNull();
    cleanup(); open("?zmin=80&zrmin=65&rated=1");                              // an address saved from the old quick view
    expect(symbols()).toEqual(["AAA"]);
    expect(document.body.textContent?.toLowerCase()).not.toMatch(forbidden);
  });

  it("sorts on the Prism Fundamental score, each part and each technical view, companies without a value last", () => {
    open("?size=50");
    fireEvent.click(screen.getByRole("button", { name: "Sort by Prism Fundamental" }));
    expect(symbols()).toEqual(["AAA", "BBB", "CCC", "FFF", "DDD", "EEE"]);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Prism Fundamental" }));
    expect(symbols()).toEqual(["FFF", "CCC", "BBB", "AAA", "DDD", "EEE"]);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Long term" }));
    expect(loc()).toContain("sort=prism_lt_score"); expect(symbols().slice(-2)).toEqual(["DDD", "EEE"]);
    fireEvent.click(screen.getByRole("button", { name: "Sort by Safety index" }));
    expect(loc()).toContain("sort=prism_risk");
  });

  it("ignores FinLit-score parameters in the address", () => {
    open("?f=high&omin=90&sort=overall");
    expect(symbols()).toHaveLength(6);
    expect(document.querySelector(".hf-count")!.textContent).toMatch(/· No filters applied$/);   // no filter read from the FinLit-score parameters (#504 S10: said on the count line)
  });

  it("selects, compares up to 4 and adds to the watchlist", () => {
    open();
    ["AAA", "BBB", "CCC"].forEach((s) => fireEvent.click(screen.getByRole("checkbox", { name: `Select ${s}` })));
    fireEvent.click(screen.getByRole("button", { name: "Compare 3" }));
    expect(loc()).toBe("/compare?c=AAA,BBB,CCC");
  });

  it("adds the selection to the watchlist", () => {
    open();
    fireEvent.click(screen.getByRole("checkbox", { name: "Select AAA" }));
    fireEvent.click(screen.getByRole("button", { name: "Add to watchlist" }));
    expect(watch.has("AAA")).toBe(true);
  });

  it("has no export buttons", () => {
    open();
    expect(screen.queryByRole("button", { name: /Export/ })).toBeNull();
  });

  it("opens the How FinLit Prism works dialog with the Prism definitions and the technical bands", () => {
    open();
    fireEvent.click(screen.getAllByRole("button", { name: /How FinLit Prism works/ })[0]);
    const d = screen.getByRole("dialog", { name: "How FinLit Prism works" });
    expect(d.textContent).toMatch(/Strong, Healthy, Average, Weak or Poor/); expect(d.textContent).not.toMatch(/80 and above|65 to 79|5 to 20 sessions|6 to 18 months|\+20 and above/);   // N-31
    expect(d.textContent).toMatch(/Uptrend, Sideways and Downtrend/);
    expect(d.textContent?.toLowerCase()).not.toMatch(forbidden);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("Advanced stock screener: every plan below Gold gets the upgrade page", () => {
  const nothing = () => {
    expect(st.loads).toBe(0);                                                  // the universe is never requested
    const page = document.body.textContent || "";
    expect(page).not.toMatch(/AAA|BBB|CCC|FFF|Rate now|Prism has rated/);          // no company of the data, no coverage line
    expect(screen.queryByRole("table", { name: /matching the filters/ })).toBeNull();
  };
  for (const plan of ["basic", "silver"] as const) {
    it(`${plan}: explanation, a labelled static example, the benefits and a Notify me button; no request, no real value`, () => {
      st.plan = plan; open();
      nothing();
      // task #542 item 18: the screener family's header, as on the Gold view (it was a page header saying "Screen every company with FinLit Prism.")
      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Advanced stock screener");
      expect(document.querySelector(".sp-head")!.textContent).toMatch(/Prism Fundamental score/);
      expect(screen.getByText("Example")).toBeTruthy();
      expect(screen.getByText(/Sample companies and figures, only to show the layout/)).toBeTruthy();
      expect(screen.getByRole("table", { hidden: true, name: /Example of the advanced stock screener/ }).textContent).toMatch(/Example Company A/);
      expect(screen.getAllByText(/Four financial-health parts, each 0 to 100/).length).toBeGreaterThan(0);
      fireEvent.click(screen.getAllByRole("button", { name: "Notify me" })[0]);   // task #961: no plan is on sale, so it offers the one email
      expect(screen.getByRole("dialog", { name: "Get one email when Gold opens." })).toBeTruthy();
      expect(st.upgrade).not.toHaveBeenCalled();
      expect(document.body.textContent?.toLowerCase()).not.toMatch(forbidden);
      expect(screen.queryByRole("link", { name: "Basic stock screener" })).toBeNull();   // task #283: retired, and no sentence compares the two
      expect(document.body.textContent).not.toMatch(/Basic stock screener|FinLit IQ/);
    });
  }
  it("a Silver response (rows with no Prism values) still renders nothing of Prism", () => {
    st.plan = "silver"; st.rows = DATA.map((r) => ({ ...r, ...Object.fromEntries(Object.keys(r).filter((k) => k.startsWith("prism_")).map((k) => [k, null])) }));
    open(); nothing();
  });

  it("V-3: the 52-week high is a filter in the header row (task #258), not an open card above the table", () => {
    open();
    expect(document.querySelector(".sx-hibar")).toBeNull();
    fireEvent.click(within(screen.getByRole("toolbar", { name: "Filters" })).getByRole("button", { name: "52-week high" }));
    expect(within(screen.getByRole("dialog", { name: "Down from 52-week high" })).getByRole("group", { name: "Quick picks" })).toBeTruthy();
  });

  it("V-5: Leader / In line / Laggard after the company name, only where the list carries one", () => {
    st.rows = DATA.map((r, i) => (i === 0 ? { ...r, lead: "leader", lead_line: "1 of 9 Banks peers" } : i === 1 ? { ...r, lead: "laggard" } : r));
    open();
    const tag = rowOf("AAA").querySelector(".sxl-tag")!;
    expect(tag.textContent).toBe("Leader"); expect(tag.getAttribute("title")).toMatch(/1 of 9 Banks peers.*past price performance only/);
    expect(rowOf("BBB").querySelector(".sxl-tag")!.textContent).toBe("Laggard");
    expect(rowOf("CCC").querySelector(".sxl-tag")).toBeNull();
  });

  // task #555 (A6) replaces V-6 (the signed number in a pill and a bar from the centre): the main table's trend cells show the same chip as every list
  it("A6: a technical cell is the trend's label as a chip; the reading is in its tooltip", () => {
    open();
    const cell = rowOf("BBB").querySelectorAll(".pzs-tv")[1]!;
    expect(cell.querySelector(".fl-tl")!.className).toBe("fl-tl lo");
    expect(cell.textContent).toBe("▼ Downtrend");
    expect(cell.getAttribute("title")).toMatch(/^Long term: Downtrend \(reading −35 on a scale of −100 to \+100\)/);
    expect(cell.querySelector(".pzs-tb")).toBeNull();
  });
});
