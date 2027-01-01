// @vitest-environment jsdom
// Task #722: /outlook rebuilt to the "Forecast studio" design pack, with EPS, on the site's real answers. The plan gate shows exactly what it showed;
// ?model=stat still opens the tested estimate; the three choices, the tiles, the chart's side panel, the three cards, the year table (with EPS and
// quarters), the FinLit growth model, the scenario planner and the questions are all there; every blank says why.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import TCS from "./__fixtures__/fc722-TCS.json";
import OREV from "./__fixtures__/ol722-TCS-revenue-mid.json";
import OPROF from "./__fixtures__/ol722-TCS-profit-mid.json";

const st = vi.hoisted(() => ({ gold: true, goldOnly: false, fc: null as unknown, fcErr: null as unknown, asked: [] as unknown[], olAsked: [] as unknown[] }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
// Forecasting is a Platinum tool (the server's outlook/router.py is_platinum; goliveData's Platinum column): st.gold now means "a Platinum member" and
// the plan check opens only for "platinum"; st.goldOnly is a Gold member, for whom the page stays locked (before, it opened and the server answered 403).
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: (t: string) => (st.gold && t === "platinum") || (st.goldOnly && t === "gold"), upgrade: vi.fn(), toast: vi.fn() }),
  TIER: { gold: { n: "Gold", ic: "crown", tc: "--t-gold" }, platinum: { n: "Platinum", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.gold ? { id: 1 } : null }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/features", () => ({ useFeature: () => false }));
vi.mock("../components/ScenarioPlanner", () => ({ ScenarioPlanner: ({ sym }: { sym: string }) => <section aria-label="Scenario planner">{sym}</section> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/screener", () => ({ useUniverse: () => ({ data: { rows: [{ symbol: "TCS", name: "Tata Consultancy Services Ltd", cls_sector: "Information Technology", price: 3100, change_pct: 0.5, market_cap: 1100000, pe: 22.5, return_1y: -8 }] } }) }));
vi.mock("../components/SearchFilters", () => ({ useIndexFilter: () => ({ idx: { data: {} }, search: (q: string) => (q ? [["INFY", "Infosys Ltd", "", 1, "INFY"]] : []) }) }));
vi.mock("../lib/forecast2", async (orig) => ({
  ...(await orig<typeof import("../lib/forecast2")>()),
  useForecast: (sym: string, _s: unknown, enabled: boolean) => { st.asked.push({ sym, enabled }); return enabled ? { data: st.fc ?? undefined, error: st.fcErr, isLoading: false, isFetching: false } : { data: undefined, error: null, isLoading: false, isFetching: false }; },
}));
vi.mock("../lib/outlook", async (orig) => ({
  ...(await orig<typeof import("../lib/outlook")>()),
  useOutlook: (_s: string, kind: string, horizon: string, values: unknown, enabled: boolean) => { st.olAsked.push({ kind, horizon, values, enabled }); return { data: enabled ? (kind === "revenue" ? OREV : OPROF) : undefined, isLoading: false, isFetching: false, error: null }; },
}));
import { OutlookIndexPage, OutlookPage } from "../pages/Outlook";

const open = (path = "/outlook/TCS") => render(
  <QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/outlook" element={<OutlookIndexPage />} /><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const tile = (name: RegExp) => screen.getAllByRole("button", { pressed: undefined }).find((b) => b.classList.contains("fcs-mt") && name.test(b.textContent ?? ""))!;
const select = (label: string) => screen.getByLabelText(label) as HTMLSelectElement;
beforeEach(() => { st.gold = true; st.fc = structuredClone(TCS); st.fcErr = null; st.asked = []; st.olAsked = []; });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("the plan gate is as before", () => {
  it("a visitor without Gold sees the same lock card, its four points, and no forecast is asked for", () => {
    st.gold = false; open();
    expect(screen.getByRole("heading", { name: "Profit and revenue forecasting" })).toBeTruthy();
    for (const p of ["Revenue and net profit estimates for the next 1, 3 or 5 years, drawn after the reported years", "Every input and its own figure shown, with the reason for any blank",
      "Use our model, or set your own expected growth rate for each input", "Statistical models tested on past results, each estimate with a range, yearly or quarterly"]) expect(screen.getByText(p)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Notify me" })).toBeTruthy();
    expect(st.asked.every((a) => (a as { enabled: boolean }).enabled === false)).toBe(true);
    expect(st.olAsked.every((a) => (a as { enabled: boolean }).enabled === false)).toBe(true);
    expect(document.querySelector(".gate.is-locked")).toBeTruthy();
    expect(screen.getByText("Questions")).toBeTruthy();        // the page's questions stay open to everyone
  });
  it("a Gold member (not Platinum) sees the Platinum lock and asks the server for nothing (the server answers forecasting to Platinum only)", () => {
    st.gold = false; st.goldOnly = true; open();
    expect(screen.getByRole("button", { name: "Notify me" })).toBeTruthy();
    expect(st.asked.every((a) => (a as { enabled: boolean }).enabled === false)).toBe(true);
    expect(st.olAsked.every((a) => (a as { enabled: boolean }).enabled === false)).toBe(true);
    st.goldOnly = false;
  });
});

describe("Gold: the studio on the real answer", () => {
  it("draws the pack's intro, the switcher with the company, the control bar, and three tiles with EPS selected", () => {
    open();
    expect(screen.getByRole("heading", { level: 1, name: "Revenue, profit & EPS forecast" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Tata Consultancy Services Ltd.*Information Technology · NSE: TCS/ })).toBeTruthy();
    expect(select("Estimate with").value).toBe("model"); expect(select("Up to year").value).toBe("3"); expect(select("Show").value).toBe("eps");
    expect([...select("Estimate with").options].map((o) => o.text)).toEqual(["Our statistical model", "All five methods, side by side", "Your assumptions"]);
    expect([...select("Up to year").options].map((o) => o.text)[2]).toBe("FY29 (Apr 2028 – Mar 2029) · 3 years ahead");
    const eps = tile(/^EPS/);
    expect(eps.getAttribute("aria-pressed")).toBe("true");
    const p29 = TCS.eps.annual.points[2], t29 = eps.textContent!;
    // task #961, fix 11: the range, then the past error, then the middle figure, smaller
    const at = [`₹${p29.lo!.toFixed(2)} – ₹${p29.hi!.toFixed(2)}`, TCS.eps.annual.pastError.text, `Middle figure ₹${p29.value!.toFixed(2)}`].map((x) => t29.indexOf(x));
    expect(at[0]).toBeGreaterThan(-1); expect(at[1]).toBeGreaterThan(at[0]); expect(at[2]).toBeGreaterThan(at[1]);
    expect(eps.querySelector(".fcs-mt-v")!.textContent).not.toContain("Middle figure"); expect(t29).toContain("in FY29");
    expect(screen.getByText(/Forecast worked out on 1 January 2027, from results up to FY26\. An estimate from past figures, not advice\./)).toBeTruthy();
    expect(screen.getByText(/3 years ahead, half of such estimates across listed companies missed by more than \d+%\./)).toBeTruthy(); expect(eps.textContent).toContain("Apr 2028 – Mar 2029");
    expect(tile(/^Revenue/).textContent).toContain("from ₹2.67 L Cr in FY26");
    expect(screen.getByText("Consolidated · FY ends March · latest year FY26")).toBeTruthy();
  });
  it("the chart card says how many years show, and the side panel lists five methods with our estimate", () => {
    open();
    expect(screen.getByText("Showing 3 of 5 years ahead · FY27 → FY29 (to Mar 2029)")).toBeTruthy();
    expect(screen.getByRole("img", { name: /EPS of Tata Consultancy Services Ltd from FY19 to FY29/ })).toBeTruthy();
    const panel = screen.getByRole("heading", { name: "How the estimate is built" }).closest(".fcs-panel") as HTMLElement;
    expect([...panel.querySelectorAll(".fcs-wrow-l")].map((e) => e.childNodes[0].textContent)).toEqual(["Latest year held flat", "Drift", "Damped trend", "Theta method", "FinLit growth model"]);
    expect(within(panel).getByText("Proprietary")).toBeTruthy();
    expect(panel.textContent).toContain(TCS.eps.annual.note);
  });
  it("tiles pick the measure; the year list moves the horizon; Play steps through the years one by one", () => {
    vi.useFakeTimers(); open();
    fireEvent.click(tile(/^Revenue/));
    expect(select("Show").value).toBe("rev"); expect(screen.getByRole("heading", { name: "Revenue · our statistical model" })).toBeTruthy();
    fireEvent.change(select("Up to year"), { target: { value: "5" } });
    expect(screen.getByText(/Showing 5 of 5 years ahead · FY27 → FY31/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Play the years/ }));
    expect(screen.getByText(/Showing 1 of 5 years ahead · FY27 \(to Mar 2027\)/)).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("Year 1 of 5");
    act(() => { vi.advanceTimersByTime(900); });
    expect(screen.getByText(/Showing 2 of 5 years ahead/)).toBeTruthy();
  });
  it("All five methods draws a line per method with its legend chip", () => {
    open(); fireEvent.change(select("Estimate with"), { target: { value: "all" } });
    expect(document.querySelectorAll(".fcs-ml").length).toBe(5);
    expect([...document.querySelectorAll(".fcs-lg")].map((b) => b.textContent)).toEqual(["Latest year held flat", "Drift", "Damped trend", "Theta method", "FinLit growth model"]);
  });
  it("Your assumptions: Lower / Middle / Higher and three boxes; a typed growth rate recalculates every year, and is kept within its limits", () => {
    open(); fireEvent.change(select("Estimate with"), { target: { value: "own" } });
    const seg = screen.getByRole("group", { name: "Case" });
    expect(within(seg).getAllByRole("button").map((b) => b.textContent)).toEqual(["Lower", "Middle", "Higher"]);
    expect(within(seg).getByRole("button", { name: "Middle" }).getAttribute("aria-pressed")).toBe("true");
    const g = screen.getByLabelText("Revenue growth a year") as HTMLInputElement;
    fireEvent.change(g, { target: { value: "10" } });
    const rev3 = 267021 * 1.1 ** 3;
    expect(tile(/^Revenue/).textContent).toContain(`₹${(rev3 / 100000).toFixed(2)} L Cr`);
    fireEvent.change(g, { target: { value: "99" } });
    expect((screen.getByLabelText("Revenue growth a year") as HTMLInputElement).value).toBe("50.0");
    expect(screen.getByText(/No range is drawn for your own numbers|no range is drawn for your own numbers/)).toBeTruthy();
  });
  it("the three equal cards: year to year, guess the EPS (reveal), how EPS is calculated", () => {
    open();
    expect(screen.getByRole("heading", { name: "Year to year" })).toBeTruthy();
    const guess = select("Your EPS guess for FY29");
    expect(guess.options[0].text).toBe("Pick a guess…");
    const reveal = screen.getByRole("button", { name: "Reveal our estimate" }) as HTMLButtonElement;
    expect(reveal.disabled).toBe(true);
    fireEvent.change(guess, { target: { value: guess.options[5].value } });
    fireEvent.click(screen.getByRole("button", { name: "Reveal our estimate" }));
    expect(document.querySelector(".fcs-reveal")!.textContent).toMatch(new RegExp(`80% range ₹.* middle figure ₹${TCS.eps.annual.points[2].value!.toFixed(2)}`));
    const f = screen.getByRole("heading", { name: "How EPS is calculated" }).closest(".fcs-l3c")!;
    expect(f.textContent).toContain("weighted average diluted shares"); expect(f.textContent).toContain(`${TCS.eps.annual.shares.value.toFixed(2)} Cr`);
  });
  it("the year table has EPS and its range by year, the reason where there is none, quarters, and a CSV", () => {
    open();
    const table = screen.getByRole("table", { name: /Revenue, net margin, net profit, diluted shares and EPS by financial year/ });
    expect(within(table).getAllByRole("columnheader").map((c) => c.textContent)).toEqual(["Year", "Revenue", "Net margin", "Net profit", "Diluted shares (Cr)", "EPS 80% range", "EPS"]);
    expect(within(table).getAllByRole("row").length).toBe(1 + TCS.eps.annual.history.length + 3);
    expect(table.textContent).toContain("₹136.01");
    const fy27 = [...table.querySelectorAll("tbody tr")].find((r) => r.textContent!.startsWith("FY27"))!, rp = TCS.kinds.revenue.annual.points[0];
    expect(fy27.children[1].textContent).toBe([rp.lo, rp.hi].map((v) => Math.round(v!).toLocaleString("en-IN")).join(" – ") + Math.round(rp.value!).toLocaleString("en-IN"));   // the range before the figure
    const noRange = TCS.eps.annual.points.slice(0, 3).filter((p) => p.lo == null);
    for (const p of noRange) expect(screen.getAllByText((_, el) => el?.textContent === `${p.period}: ${p.rangeReason}`).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Quarterly" }));
    expect(screen.getByRole("table", { name: /quarterly revenue and net profit/ })).toBeTruthy();
    expect(screen.getByText(/EPS is estimated by year only/)).toBeTruthy();
  });
  it("keeps the FinLit growth model (inputs, your rates, takeaways) without a single weight (task #961, fix 11), the scenario planner and the questions", () => {
    open();
    const gm = screen.getByRole("region", { name: "FinLit growth model" });
    expect(within(gm).getByRole("table", { name: /^Inputs to the revenue growth rate$/ })).toBeTruthy();
    expect(within(gm).getAllByRole("textbox", { name: /Your rate for/ }).length).toBe(OREV.rate.rows.length);
    expect(gm.textContent).toContain("In FinLit's test on the past results of more than 1,100 listed companies");
    expect(gm.textContent).not.toMatch(/weight/i);
    expect(st.olAsked.some((a) => (a as { horizon: string; enabled: boolean }).horizon === "mid" && (a as { enabled: boolean }).enabled)).toBe(true);
    expect(screen.getByRole("region", { name: "Scenario planner" }).textContent).toBe("TCS");
    const q = document.getElementById("faq")!;
    fireEvent.click(within(q).getByRole("button", { name: /How is EPS worked out\?/ }));
    expect(q.textContent).toContain("divided by the latest reported diluted share count");
    expect(screen.getByText(/^Estimates from past results, not a prediction or advice\. Information only, not investment advice\./)).toBeTruthy();
  });
  it("the model card: eight named methods (with the net profit rule of known issue cz), this company's own check and the accuracy across companies", () => {
    open();
    const card = screen.getAllByRole("heading", { name: "Our statistical model" })[0].closest(".fcs-card")!;
    expect(card.querySelectorAll(".fcs-mdl-li").length).toBe(8);
    expect(card.textContent).toContain("How it did on this company");
    for (const c of TCS.kinds.revenue.annual.check) expect(card.textContent).toContain(c.period);
    expect(card.textContent).toContain("How close it came across listed companies");
  });
});

describe("?model= and every blank says why", () => {
  it("?model=stat (the company report's link) opens on our statistical model; ?model=all on the five methods", () => {
    open("/outlook/TCS?model=stat"); expect(select("Estimate with").value).toBe("model"); cleanup();
    open("/outlook/TCS?model=all"); expect(select("Estimate with").value).toBe("all");
  });
  it("a company with too short a history shows the empty state with the server's reason", () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const fc = structuredClone(TCS) as any;
    const why = "Needs at least 4 years reported one after another for a tested estimate; the latest unbroken run has 3.";
    fc.kinds.revenue.annual = { ...fc.kinds.revenue.annual, available: false, reason: why, points: [] };
    fc.kinds.profit.annual = { ...fc.kinds.profit.annual, available: false, reason: why, points: [] };
    fc.eps.annual = { ...fc.eps.annual, available: false, reason: `No EPS estimate, because there is no net profit estimate: ${why}`, points: [] };
    st.fc = fc; open();
    expect(screen.getByRole("heading", { name: "Not enough history to estimate" })).toBeTruthy();
    expect(screen.getByText(why)).toBeTruthy();
  });
  it("a company whose report is not stored says so", () => {
    st.fc = null; st.fcErr = { status: 404, body: {} }; open();
    expect(screen.getByText(/This company's report is not stored yet/)).toBeTruthy();
  });
  it("an EPS blank names its reason on the tile", () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const fc = structuredClone(TCS) as any; fc.eps.annual = { ...fc.eps.annual, available: false, reason: "The latest year's diluted share count (FY26) is not stored, so the profit estimate cannot be turned into EPS.", points: [] };
    st.fc = fc; open();
    expect(tile(/^EPS/).textContent).toContain("No forecast: The latest year's diluted share count (FY26) is not stored");
  });
  it("the /outlook start page has the intro and the switcher, and opens a company from it", () => {
    open("/outlook");
    expect(screen.getByRole("heading", { level: 1, name: "Revenue, profit & EPS forecast" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Choose a company/ }));
    const dlg = screen.getByRole("dialog", { name: "Choose a company" });
    expect(within(dlg).getAllByRole("link").map((l) => l.textContent).slice(0, 5)).toEqual(["RReliance", "TTCS", "HBHDFC Bank", "IInfosys", "IBICICI Bank"]);
    fireEvent.change(within(dlg).getByRole("searchbox"), { target: { value: "inf" } });
    expect(within(dlg).getByRole("link", { name: /Infosys Ltd/ }).getAttribute("href")).toBe("/outlook/INFY");
  });
});
