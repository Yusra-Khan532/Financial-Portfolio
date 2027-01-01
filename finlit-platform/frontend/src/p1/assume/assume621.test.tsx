// @vitest-environment jsdom
// Task #621, pack 05 (What this number assumes): the short folding panel on Stress Lab (under the result), Profit and revenue forecasting and Reverse
// valuation (with the result). Open by default and folds; its link scrolls to the tool's own Assumptions section and lights it; its figures are the
// page's own; with the p1_assume switch off the pages are exactly as before; no row ever names a weight, a cut-off or a look-back.
import { tagShows } from "../../components/NewTag";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import fixture from "../../../public/demo/stress-page.json";
import { draw } from "../../stress/harness";
import { FOOT, FORBIDDEN, LABELS, LEAVES_OUT, LINK, TITLE, panelHtml } from "./assume";
import { outlookRows, reverseRows } from "./rows";
import type { Outlook } from "../../lib/outlook";

const st = vi.hoisted(() => ({ on: true, fin: null as unknown }));
import FC from "../../forecastStudio/__fixtures__/fc722-TCS.json";
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("../../lib/features", () => ({ useFeature: (n: string) => n === "p1_assume" && st.on }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" } } }));
vi.mock("../../lib/auth", () => ({ useAuth: () => ({ user: { id: 1 } }) }));
vi.mock("../../lib/demo", () => ({ DEMO: false }));
vi.mock("../../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, usePlanLocked: () => false }));
vi.mock("../../components/OutlookPicker", () => ({ OutlookPicker: () => <section aria-label="picker" /> }));
vi.mock("../../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../../components/ScenarioPlanner", () => ({ ScenarioPlanner: () => <section aria-label="Scenario planner" /> }));
vi.mock("../../lib/forecast2", async (orig) => ({ ...(await orig<typeof import("../../lib/forecast2")>()), useForecast: () => ({ data: FC, isLoading: false, isFetching: false, error: null }) }));
vi.mock("../../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: {} }, search: () => [], facets: [], filter: {}, setFilter: () => {}, count: 0, on: false, hidden: () => 0 }),
}));
const OD = {
  symbol: "TCS", statement: "consolidated", kind: "profit", mode: "model", name: "Tata Consultancy Services", isLender: false, asOf: { yearly: "FY26" }, reportGeneratedAt: null,
  weights: {}, defaultWeights: {}, adjustedYears: [], horizon: { key: "mid", years: 3, label: "Mid-term", span: "3 years" }, history: { unit: "Cr", points: [] },
  rate: { ratePct: 8.37, rows: [{ key: "co_1y", label: "Company growth, last year", status: "ok", method: "Reported", valuePct: 8.5, weightPct: 100, effectiveWeightPct: 100, contributionPts: 8.37 }], unavailable: [], weightLeftPct: 0 },
  forecast: { available: true, reason: null, rule: "The weighted rate is held constant for every forecast year.", base: { period: "FY26", valueCr: 48797 },
    years: [{ period: "FY27", valueCr: 52881, growthPct: 8.37, changeCr: 4084 }, { period: "FY28", valueCr: 57307, growthPct: 8.37, changeCr: 4426 }, { period: "FY29", valueCr: 62104, growthPct: 8.37, changeCr: 4797 }] },
  inputCapPct: 40, minPeers: 5, disclaimer: "Estimates, not predictions.",
} as unknown as Outlook;
vi.mock("../../lib/outlook", async (orig) => ({ ...(await orig<typeof import("../../lib/outlook")>()), useOutlook: () => ({ data: OD, isLoading: false, isFetching: false, error: null }) }));
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async () => ({ symbol: "ABC", name: "ABC Ltd", sector: "IT", price: 100, priceAsOf: "2026-11-10", marketCap: 5000, shares: { diluted: 50, implied: 50 }, netDebt: { value: 500, period: "FY26" } }),
  useSection: () => ({ data: st.fin, isFetching: false }),
}));
import { OutlookPage } from "../../pages/Outlook";
import { ReverseValuationPage } from "../../pages/ReverseValuation";
const TITLE_RE = tagShows("assumptions") ? /^What this number assumesNew/ : /^What this number assumes(?!New)/;   // task #660 (27 Dec 2026, C10): the tag goes by itself after 14 days

const scrolled: Element[] = [];
beforeEach(() => {
  st.on = true; scrolled.length = 0;
  Element.prototype.scrollIntoView = function (this: Element) { scrolled.push(this); } as never;
  window.scrollTo = vi.fn() as never;
});
afterEach(() => { cleanup(); vi.useRealTimers(); });
const rowsOf = (root: ParentNode) => [...root.querySelectorAll(".p1-as dt")].map((dt) => [dt.textContent, dt.nextElementSibling?.textContent ?? ""]);
const panelChecks = (p: Element) => {
  expect(p.closest(".p1-root")?.getAttribute("data-p1")).toBe("assume");
  const det = p as HTMLDetailsElement;
  expect(det.tagName).toBe("DETAILS"); expect(det.open).toBe(true);                                     // open by default
  expect(det.querySelector("summary")!.textContent).toMatch(new RegExp("^" + TITLE + "New"));
  expect([...det.querySelectorAll("dt")].map((d) => d.textContent)).toEqual([...LABELS]);              // Starts from · Changes · Holds the same · Leaves out · Data to
  expect(det.querySelector(".p1-asf")!.textContent).toContain(FOOT);
  for (const [, v] of rowsOf(det)) { expect(v).not.toMatch(FORBIDDEN); expect(v).not.toMatch(/NaN|undefined|null|Infinity|—|–/); expect(v).not.toMatch(/\b(buy|sell|hold|target|avoid|accumulate)\b/i); }
  // every class inside the panel is a p1- class (COMMON-RULES)
  for (const el of det.closest(".p1-root")!.querySelectorAll("[class]")) for (const c of el.classList) expect(c).toMatch(/^p1/);
};

describe("the fixed words", () => {
  it("never name a FinLit Prism weight, cut-off or look-back, and the test pattern catches them", () => {
    for (const v of Object.values(LEAVES_OUT)) expect(v).not.toMatch(FORBIDDEN);
    for (const v of Object.values(LINK)) expect(v).not.toMatch(FORBIDDEN);
    expect(FOOT).toBe("Illustrative, not a forecast and not advice.");
    expect(LINK.stress).toBe("Every assumption, with its source → section 7");
    for (const bad of ["the 0.35 weight", "a cut-off of 40", "cutoff", "look-back", "lookback", "90 days window", "12 months period"]) expect(bad).toMatch(FORBIDDEN);
  });
  it("escape what they draw", () => {
    const h = panelHtml([{ label: "Starts from", value: "<img src=x onerror=1>" }], "stress", true, true);
    expect(h).not.toContain("<img"); expect(h).toContain("&lt;img");
  });
});

describe("Stress Lab: under the result", () => {
  it("draws the panel inside section 3 'The result', open, with the page's own figures; it folds, keeps the choice and its link goes to section 7 and lights it", async () => {
    const { root } = draw({ ...fixture, plan: "gold" }, "single", null, { assume: true });
    const head = root.getElementById("head")!, panel = head.querySelector("details.p1-as")!;
    expect(panel).toBeTruthy();
    expect(head.lastElementChild!.contains(panel)).toBe(true);                                             // under the result, the last thing in its card
    expect(root.getElementById("sx-result")!.contains(panel)).toBe(true);
    panelChecks(panel);
    const rows = Object.fromEntries(rowsOf(panel)), kpis = head.querySelector(".kpis")!.textContent!;
    // the figures equal the page's: EPS and EBITDA before the shock as the result tiles show them, the base window and the Data to date as the strip shows them
    const eps = rows["Starts from"].match(/earnings per share (₹\d+\.\d{2})/)![1], ebitda = rows["Starts from"].match(/EBITDA (₹[\d,]+ Cr)/)![1], margin = rows["Starts from"].match(/\(([\d.]+%) margin\)/)![1];
    expect(kpis).toContain(eps + " → "); expect(kpis).toContain(ebitda + " → "); expect(kpis).toContain("from " + margin);
    const strip = root.getElementById("costrip")!.textContent!;
    expect(strip).toContain(rows["Data to"].split(" · ")[0]);
    expect(rows["Starts from"]).toContain(strip.match(/Four quarters, ([A-Z][a-z]{2} \d{4} to [A-Z][a-z]{2} \d{4})/)![1]);
    const rev = rows["Starts from"].match(/revenue (₹[\d,]+ Cr)/)![1];
    expect(root.getElementById("tbl")!.textContent).toContain(rev.replace(" Cr", "").replace("₹", ""));
    expect(rows.Changes).toMatch(/^The ‘Today’ shock: crude oil [+−]\d/); expect(rows.Changes).toMatch(/held for a year\.$/);
    expect(rows["Holds the same"]).toMatch(/^The share count \([\d,.]+ Cr\), the tax rate \([\d.]+%\), debt \((−)?₹[\d,]+ Cr\) and the company’s mix of costs in the base quarters\.$/);
    expect(rows["Leaves out"]).toBe(LEAVES_OUT.stress);
    expect(rows["Data to"]).toMatch(/^\d{1,2} [A-Z][a-z]{2} \d{4}( · share price of the \d{1,2} [A-Z][a-z]{2} \d{4} close)?$/);
    // folds, and a new result (another scenario) keeps it folded
    (panel as HTMLDetailsElement).open = false; panel.dispatchEvent(new Event("toggle"));
    ([...root.querySelectorAll(".chip")].find((c) => /Custom/.test(c.textContent || "")) as HTMLElement).click();
    (root.querySelector('[data-pers="permanent"]') as HTMLElement).click();
    const again = root.getElementById("head")!.querySelector("details.p1-as") as HTMLDetailsElement;
    expect(again).not.toBe(panel); expect(again.open).toBe(false);
    again.open = true; again.dispatchEvent(new Event("toggle"));
    expect(rowsOf(root.getElementById("head")!).find((x) => x[0] === "Changes")![1]).toMatch(/held for good\.$/);
    // the link: scrolls to the Assumptions step and lights the Assumptions card
    vi.useFakeTimers();
    (root.querySelector("[data-p1go]") as HTMLElement).click();
    expect(window.scrollTo).toHaveBeenCalled();
    expect(root.getElementById("sx-asm")!.classList.contains("p1-flash")).toBe(true);
    vi.advanceTimersByTime(2100);
    expect(root.getElementById("sx-asm")!.classList.contains("p1-flash")).toBe(false);
  });
  it("marks a custom shock and changed settings as the reader's own", () => {
    const { root } = draw({ ...fixture, plan: "gold" }, "single", null, { assume: true });
    const chip = [...root.querySelectorAll(".chip")].find((c) => /Custom/.test(c.textContent || "")) as HTMLElement;
    chip.click();
    expect(rowsOf(root.getElementById("head")!).find((x) => x[0] === "Changes")![1]).toMatch(/^Your custom shock \(your input\): /);
  });
  it("is not there without the switch, and the result is the same either way", () => {
    const off = draw(fixture, "single", null, {}).root, on = draw(fixture, "single", null, { assume: true }).root;
    expect(off.querySelector(".p1-root, .p1-as")).toBeNull();
    const headOn = on.getElementById("head")!.cloneNode(true) as HTMLElement; headOn.querySelector(".p1-root")!.remove();
    expect(headOn.innerHTML).toBe(off.getElementById("head")!.innerHTML);
    expect(on.getElementById("asm")!.innerHTML).toBe(off.getElementById("asm")!.innerHTML);   // the full Assumptions section is unchanged
  });
  it("is not drawn in Compare two", () => {
    const { root } = draw({ ...fixture, plan: "gold" }, "compare", { company: JSON.parse(JSON.stringify(fixture.company)), scenarios: fixture.scenarios, history: [], same_quarter: true, picked: false }, { assume: true });
    expect(root.querySelector(".p1-as")).toBeNull();
  });
});

const openOutlook = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/outlook/TCS"]}><Routes><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
// task #722: the forecasting page is the Forecast studio; the panel sits in its FinLit growth model card, under the inputs table and the takeaways,
// and its link goes to that table ("How this estimate is built")
describe("Profit and revenue forecasting: beside the result", () => {
  it("sits in the FinLit growth model card after its inputs table and takeaways, open, with the page's figures; its link scrolls to the table and lights it", async () => {
    openOutlook();
    const panel = document.querySelector("details.p1-as")!;
    const card = document.querySelector(".fcs-gmc")!, table = card.querySelector(".fcs-gm-tw")!;
    expect(panel.closest(".fcs-gmc")).toBe(card);
    expect(panel.closest(".p1-root")!.previousElementSibling).toBe(card.querySelector(".fcs-take"));
    expect(table.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    panelChecks(panel);
    const rows = Object.fromEntries(rowsOf(panel));
    expect(rows["Starts from"]).toBe("Tata Consultancy Services’s reported net profit for FY26, consolidated statements: ₹48,797 Cr.");
    expect(rows.Changes).toBe("The company’s own past growth, its sector’s and its profit margin trend, combined into one yearly growth rate of +8.37%, applied to each year from FY27 to FY29: ₹52,881 Cr for FY27, ₹62,104 Cr for FY29.");
    expect(rows["Data to"]).toBe("Latest reported year FY26 · profit estimate");
    vi.useFakeTimers();
    fireEvent.click(screen.getByRole("button", { name: LINK.outlook }));
    act(() => { vi.advanceTimersByTime(1); });
    expect(scrolled).toContain(table); expect(table.classList.contains("p1-flash")).toBe(true);
    fireEvent.click(panel.querySelector("summary")!);   // folds
    expect((panel as HTMLDetailsElement).open).toBe(false);
  });
  it("is absent with the switch off, and the rest of the card is the same", () => {
    openOutlook(); const on = document.querySelector(".fcs-gmc")!.cloneNode(true) as HTMLElement; on.querySelector(".p1-root")!.remove(); cleanup();
    st.on = false; openOutlook();
    expect(document.querySelector(".p1-root, .p1-as")).toBeNull();
    expect(document.querySelector(".fcs-gmc")!.innerHTML).toBe(on.innerHTML);
  });
  it("marks the member's own rates and is not drawn without an estimate", () => {
    const own = outlookRows({ ...OD, mode: "custom", kind: "revenue" } as Outlook)!;
    expect(own[1].value).toMatch(/^Your growth rates \(your input\), combined/); expect(own[0].value).toContain("reported revenue");
    expect(outlookRows({ ...OD, forecast: { ...OD.forecast, available: false } } as Outlook)).toBeNull();
    expect(outlookRows({ ...OD, rate: { ...OD.rate, ratePct: null } } as Outlook)).toBeNull();
  });
});

const years = (n: number) => Array.from({ length: n }, (_, i) => `FY${20 + i}`);
const fin = (rev: number[], op: number[]) => ({ yearly: { pl: { unit: "Cr", period: "year", periods: years(rev.length), periodEnds: [], rows: { revenue: rev, operating_profit: op } } } });
const openReverse = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/reverse-valuation?sym=ABC"]}><ReverseValuationPage /></MemoryRouter></QueryClientProvider>);
describe("Reverse valuation: with the result", () => {
  it("sits right after the result card, open, with the result's own figures; its link opens 'Every assumption, its source and the date', scrolls to it and lights it", async () => {
    st.fin = fin([600, 700, 820, 950, 1100, 1250], [100, 125, 150, 175, 205, 240]);
    openReverse();
    await waitFor(() => expect(document.querySelector("details.p1-as")).toBeTruthy());
    const panel = document.querySelector("details.p1-as")!, res = document.querySelector(".rv-res")!;
    expect(res.nextElementSibling).toBe(panel.closest(".p1-root")); expect(res.contains(panel)).toBe(false);   // outside the result's live region
    panelChecks(panel);
    const rows = Object.fromEntries(rowsOf(panel)), tiles = [...res.querySelectorAll(".rv-tiles b")].map((b) => b.textContent);
    const need = tiles[0]!, marginN = tiles[1]!, mult = tiles[2]!, r = tiles[3]!;
    expect(rows.Changes).toContain(`Revenue grows ${need} a year (solved) for 10 years`);
    expect(rows.Changes).toContain(`the EBITDA margin moves to ${marginN}`); expect(rows.Changes).toContain(`valued at ${mult} EBITDA after year 10`);
    expect(rows.Changes).toContain(`discounted at ${r} a year`); expect(rows.Changes).toMatch(new RegExp(`Required revenue CAGR: ${need.replace(".", "\\.")}\\.$`));
    expect(rows.Changes).not.toContain("(your input)");                                                  // nothing typed yet: the company's own figures
    expect(rows["Starts from"]).toBe("ABC Ltd’s reported revenue for FY25, ₹1,250 Cr, at an EBITDA margin of 19.2%; today’s price ₹100.00 (market value ₹5,000 Cr).");
    expect(rows["Holds the same"]).toContain("The share count (50.00 crore), net debt (₹500 Cr), tax on operating profit 25%");
    const src = document.querySelector(".rv-dr details") as HTMLDetailsElement, srcText = src.textContent!;
    for (const x of ["₹100.00", "₹5,000 Cr", "₹500 Cr", "50.00 crore", "₹1,250 Cr", "19.2%"]) expect(srcText).toContain(x);
    expect(rows["Data to"]).toBe(`Price of ${srcText.match(/Latest price, ([^<]+?\d{4})/)![1]} · reported figures to FY25 · net debt FY26`);
    expect(src.open).toBe(false);
    vi.useFakeTimers();
    fireEvent.click(screen.getByRole("button", { name: LINK.reverse }));
    expect(src.open).toBe(true);
    act(() => { vi.advanceTimersByTime(1); });
    expect(scrolled).toContain(src); expect(src.classList.contains("p1-flash")).toBe(true);
    vi.useRealTimers();
    // a typed input is marked as the member's own, and the figure follows it
    fireEvent.change([...document.querySelectorAll(".rv-f")].find((f) => /^Discount rate \(required return\)/.test(f.querySelector(".rv-fl")?.textContent ?? ""))!.querySelector("input")!, { target: { value: "14" } });
    await waitFor(() => expect(Object.fromEntries(rowsOf(document))["Changes"]).toContain("discounted at 14.0% a year (your input)"));
  });
  it("is absent with the switch off", async () => {
    st.on = false; st.fin = fin([600, 700, 820, 950, 1100, 1250], [100, 125, 150, 175, 205, 240]);
    openReverse();
    await waitFor(() => expect(screen.getByText(/revenue must grow/)).toBeTruthy());
    expect(document.querySelector(".p1-root, .p1-as")).toBeNull();
  });
  it("names the solved input and the perpetuity choice", () => {
    const f1 = (v: number | null | undefined, d = 1) => (v == null ? "—" : v.toFixed(d)), rs = (v: number | null | undefined, d = 0) => `₹${(v ?? 0).toFixed(d)}`;
    const rows = reverseRows({ name: "X", price: 10, priceAsOf: null, marketCap: 100, netDebt: 0, netDebtPeriod: null, shares: 10, period: "FY26", mode: "return", need: 13.2, reqLabel: "Implied annual return", reqUnit: "%",
      s: { rev0: 100, margin0: 20, marginN: 22, g: 9, exitMultiple: 12, r: 13.2, years: 10, taxPct: 25, depPct: 3, capexPct: 4, nwcPct: 10 }, terminal: "perpetuity", termG: "5", growthPath: "fade", marginPath: "scurve", yours: { g: true }, f1, rs, day: (s) => s });
    expect(rows[1].value).toBe("Revenue grows 9.0% a year (your input) for 10 years, fading; the EBITDA margin moves to 22.0% along an S-curve; the business is growing 5% a year for good after year 10 (your input); future cash is discounted at 13.2% a year (solved). Implied annual return: 13.2%.");
    expect(rows[4].value).toBe("Reported figures to FY26");
    for (const r of rows) expect(r.value).not.toMatch(FORBIDDEN);
  });
});
