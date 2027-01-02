// @vitest-environment jsdom
// Task #724 (Chinmay Jain, 14 Dec 2026): "The revenue forecasting being done with new models shall be reflected on the revenue profit and eps forecasting
// in company report section financials". The company report's forecast card (Financials) shows the Forecast studio's "Our statistical model" for
// revenue, net profit AND EPS, from the same GET /api/forecast answer read through the studio's own code, with the tested ranges and the EPS rule, and
// links to the studio. Plans as before: only a plan the server answers (Platinum) is asked for figures; everyone else sees the card as it was.
// The side-by-side test renders the studio page itself on the same answer and compares every figure.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";
import { ApiError } from "../lib/api";
import type { PlanKey } from "../lib/auth";
import TCS from "../forecastStudio/__fixtures__/fc722-TCS.json";
import HDFCBANK from "../forecastStudio/__fixtures__/fc722-HDFCBANK.json";
import OREV from "../forecastStudio/__fixtures__/ol722-TCS-revenue-mid.json";
import OPROF from "../forecastStudio/__fixtures__/ol722-TCS-profit-mid.json";

const st = vi.hoisted(() => ({ plan: "platinum" as string, user: { id: 1 } as { id: number } | null, fc: null as unknown, err: null as unknown, loading: false, asked: [] as { sym: string; statement: unknown; enabled: boolean }[] }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("../lib/ui", async (orig) => {
  const real = await orig<typeof import("../lib/ui")>();
  const { tierOf } = await import("../lib/auth");
  const ui = () => ({ has: (g: Parameters<typeof real.passes>[0]) => real.passes(g, tierOf(st.plan), st.plan as PlanKey), upgrade: vi.fn(), toast: vi.fn(), theme: "dark" });
  return { ...real, useUI: ui, useUIMaybe: ui };
});
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: st.user }), useAuthMaybe: () => ({ user: st.user }) }));
vi.mock("../lib/demo", async (orig) => ({ ...(await orig<typeof import("../lib/demo")>()), DEMO: false }));
vi.mock("../lib/features", () => ({ useFeature: () => false }));
vi.mock("../components/ScenarioPlanner", () => ({ ScenarioPlanner: () => null }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/screener", () => ({ useUniverse: () => ({ data: { rows: [] } }) }));
vi.mock("../components/SearchFilters", () => ({ useIndexFilter: () => ({ idx: { data: {} }, search: () => [] }) }));
vi.mock("../lib/forecast2", async (orig) => ({
  ...(await orig<typeof import("../lib/forecast2")>()),
  useForecast: (sym: string, statement: unknown, enabled: boolean) => {
    st.asked.push({ sym, statement, enabled });
    if (!enabled) return { data: undefined, error: null, isLoading: false };
    return st.loading ? { data: undefined, error: null, isLoading: true } : { data: st.err ? undefined : st.fc ?? undefined, error: st.err, isLoading: false };
  },
}));
vi.mock("../lib/outlook", async (orig) => ({ ...(await orig<typeof import("../lib/outlook")>()), useOutlook: (_s: string, kind: string, _h: string, _v: unknown, enabled: boolean) => ({ data: enabled ? (kind === "revenue" ? OREV : OPROF) : undefined, isLoading: false, error: null }) }));
import { ForecastCard, MODEL_FOOT } from "./ForecastCard";
import { OutlookPage } from "../pages/Outlook";
import { InfoProvider } from "../components/Info";
import { buildStudio } from "../forecastStudio/data";
import { metricsFor } from "../forecastStudio/format";
import { cardFigures, epsCaveat, modelInfo } from "../forecastStudio/reportCard";
import type { Forecast2 } from "../lib/forecast2";

// the section's own yearly P&L (TCS-like, FY19 to FY26): the card as it was reads it; the model card needs it only to know the section has years
const PL = { periods: ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
  rows: { revenue: [146463, 156949, 164177, 191754, 225458, 240893, 255324, 267021], net_profit: [31472, 32340, 32430, 38327, 42147, 45908, 48553, 49210] } } as unknown as Table;
const fin = (symbol = "TCS", statement = "consolidated") => ({ meta: { symbol, statement }, yearly: { pl: PL, bs: { periods: [], rows: {} }, cf: { periods: [], rows: {} } }, quarterly: { pl: { periods: [], rows: {} } } }) as unknown as Financials;
const card = (f = fin()) => render(<QueryClientProvider client={new QueryClient()}><InfoProvider><MemoryRouter><ForecastCard f={f} /></MemoryRouter></InfoProvider></QueryClientProvider>);
const half = (k: "rev" | "np" | "eps") => document.querySelector(`[data-testid="forecast-card"] [data-measure="${k}"]`) as HTMLElement;
const value = (k: "rev" | "np" | "eps") => half(k).querySelector(".fcst-v b")!.textContent;
const chip = (k: "rev" | "np" | "eps", span: string) => within(within(half(k)).getByRole("group")).getByRole("button", { name: new RegExp(`^${span}`) });
const ADVICE = /\b(buy|sell|hold|target|price target|avoid|accumulate|best|multibagger|top pick|should|will grow)\b/i;

afterEach(cleanup);
beforeEach(() => { st.plan = "platinum"; st.user = { id: 1 }; st.fc = structuredClone(TCS); st.err = null; st.loading = false; st.asked = []; });

describe("Platinum: the studio's model on the company report", () => {
  it("asks /api/forecast for the statement the section shows, and shows revenue, net profit and EPS 3 years ahead from the studio's own figures", () => {
    card();
    expect(st.asked).toEqual([{ sym: "TCS", statement: "consolidated", enabled: true }]);
    expect(screen.getByTestId("forecast-card").getAttribute("data-source")).toBe("forecast-studio");
    expect([...document.querySelectorAll(".fcst-l")].map((e) => e.textContent)).toEqual(["Revenue (Forecast)", "Net profit (Forecast)", "EPS (Forecast)"]);
    const s = buildStudio(TCS as unknown as Forecast2), M = metricsFor(false);
    // task #961, fix 11: the range is the figure shown, then the past error, then the middle figure, smaller
    expect(value("rev")).toBe(`${M.rev.fmt(s.est[2].revLo)} – ${M.rev.fmt(s.est[2].revHi)}`);
    expect(value("np")).toBe(`${M.np.fmt(s.est[2].npLo)} – ${M.np.fmt(s.est[2].npHi)}`); expect(value("eps")).toBe(`${M.eps.fmt(s.est[2].epsLo)} – ${M.eps.fmt(s.est[2].epsHi)}`);
    for (const k of ["rev", "np", "eps"] as const) {
      const t = half(k).textContent!, at = ["80% range for FY29", s.past[k]!.text, "Middle figure"].map((x) => t.indexOf(x));
      expect(at[0]).toBeGreaterThan(t.indexOf(value(k)!)); expect(at[1]).toBeGreaterThan(at[0]); expect(at[2]).toBeGreaterThan(at[1]);
    }
    expect(half("rev").querySelector(".fcst-y")!.textContent).toBe("Middle figure ₹3.26 L Cr (Apr 2028 – Mar 2029), from ₹2.67 L Cr in FY26 · +6.9% a year");
    expect(half("np").querySelector(".fcst-y")!.textContent).toContain("Follows the revenue forecast"); expect(half("eps").querySelector(".fcst-y")!.textContent).toContain("Follows the net profit forecast");
    for (const k of ["np", "eps"] as const) expect(half(k).textContent).not.toMatch(/% a year/);      // no growth rate of its own
    expect(screen.getByText("Forecast worked out on 1 January 2027. An estimate from past figures, not advice.")).toBeTruthy();
    // no past-growth arithmetic any more for this plan
    expect(document.body.textContent).not.toMatch(/CAGR|At the 3-year rate|If past growth carried on/);
  });
  it("1Y · 3Y · 5Y: one press moves all three halves; no chip carries a growth rate", () => {
    card();
    for (const k of ["rev", "np", "eps"] as const) expect(within(within(half(k)).getByRole("group")).getAllByRole("button").map((b) => b.textContent?.slice(0, 2))).toEqual(["1Y", "3Y", "5Y"]);
    expect(chip("rev", "3Y").getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(chip("eps", "1Y"));
    expect(half("rev").textContent).toContain("Middle figure ₹2.86 L Cr");
    expect(half("np").querySelector(".fcst-y")!.textContent).toContain("(Apr 2026 – Mar 2027), from ₹49,210 Cr in FY26");
    for (const k of ["rev", "np", "eps"] as const) expect(chip(k, "1Y").getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(chip("rev", "5Y"));
    expect(half("rev").textContent).toContain("Middle figure ₹3.71 L Cr");
    expect(chip("rev", "5Y").textContent).toBe("5Y");
    expect(chip("rev", "1Y").getAttribute("title")).toMatch(/^Revenue, our statistical model for FY27: ₹.* to ₹.*, middle figure ₹2\.86 L Cr\. Press to show FY27\.$/);
  });
  it("a very wide range and an unchecked one are called that; a year without a range shows no figure and says why", () => {
    const fc = structuredClone(TCS) as unknown as Forecast2, p = fc.kinds.revenue.annual.points!;
    p[0] = { ...p[0], rangeWide: true }; p[2] = { ...p[2], value: null, lo: null, hi: null, rangeReason: "No past tests for this horizon yet, so no measured range." }; p[4] = { ...p[4], rangeWide: false, rangeChecked: false };
    st.fc = fc; card();
    expect(value("rev")).toBe("—"); expect(half("rev").querySelector(".fcst-y")!.textContent).toBe("No past tests for this horizon yet, so no measured range.");
    fireEvent.click(chip("rev", "1Y")); expect(half("rev").querySelector(".fcst-r1")!.textContent).toBe("80% range for FY27, very wide");
    fireEvent.click(chip("rev", "5Y")); expect(half("rev").querySelector(".fcst-r1")!.textContent).toBe("80% range for FY31, not yet checked on later results");
  });
  it("EPS carries its rule: net profit estimate ÷ the latest diluted shares, its range the profit range divided the same way, not tested on EPS", () => {
    card();
    const e = half("eps").querySelector(".fcst-e")!;
    expect(e.textContent).toBe("EPS = net profit estimate ÷ FY26 diluted shares (361.81 Cr). Its range is the net profit range divided the same way; it is not tested on EPS.");
    expect(half("rev").querySelector(".fcst-e")).toBeNull();
    // the arithmetic holds: EPS estimate = net profit estimate / shares, the range the profit range / shares
    const s = buildStudio(TCS as unknown as Forecast2), r = s.est[0];
    expect(r.eps).toBeCloseTo((r.np as number) / 361.81, 1); expect(r.epsLo).toBeCloseTo((r.npLo as number) / 361.81, 1);
  });
  it("the foot says what it is and links to the Forecast studio (?model=stat still opens Our statistical model); the (i) explains the model", () => {
    card();
    const a = screen.getByRole("link", { name: /Open in Forecast studio/ });
    expect(a.getAttribute("href")).toBe("/outlook/TCS?model=stat");
    expect(a.closest(".fcst-n")!.textContent).toBe(`${MODEL_FOOT} · Open in Forecast studio →`);
    expect(MODEL_FOOT).toContain("Estimates, not predictions or advice");
    fireEvent.click(screen.getByRole("button", { name: /Forecast/ }));
    const pop = (document.querySelector(".pop") as HTMLElement).textContent ?? "";
    expect(pop).toContain("Our statistical model: the same estimates as the Forecast studio");
    expect(pop).toContain(TCS.eps.annual.note);
    expect(pop).toContain(TCS.kinds.revenue.annual.method);
    expect(pop).toContain("Information only, not investment advice.");
  });
  it("standalone accounts in the section: asks for standalone", () => {
    card(fin("TCS", "standalone"));
    expect(st.asked[0]).toEqual({ sym: "TCS", statement: "standalone", enabled: true });
  });
  it("a bank: revenue is total income (named so on the card, said in the (i)), and its figures are the studio's", () => {
    st.fc = structuredClone(HDFCBANK);
    card(fin("HDFCBANK"));
    expect([...document.querySelectorAll(".fcst-l")].map((e) => e.textContent)).toEqual(["Total income (Forecast)", "Net profit (Forecast)", "EPS (Forecast)"]);
    expect(half("rev").textContent).toContain("Middle figure ₹7.58 L Cr");
    expect(modelInfo(buildStudio(HDFCBANK as unknown as Forecast2)).what).toContain("Revenue here is total income (interest and other income)");
  });
});

describe("side by side: every figure on the report equals the Forecast studio's for the same company", () => {
  const studioTiles = () => Object.fromEntries([...document.querySelectorAll(".fcs-mt")].map((b) => [b.querySelector(".fcs-lbl")!.textContent!.replace(/ in FY\d+$/, ""), b.querySelector(".fcs-mt-v .fcs-num")!.textContent]));
  for (const [sym, fx] of [["TCS", TCS], ["HDFCBANK", HDFCBANK]] as const) {
    it(`${sym}: 1, 3 and 5 years ahead, revenue, net profit and EPS`, () => {
      st.fc = structuredClone(fx);
      const page = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[`/outlook/${sym}`]}><Routes><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
      const studioAt = (h: number) => { fireEvent.change(page.getByLabelText("Up to year"), { target: { value: String(h) } }); return studioTiles(); };
      const want = { 1: studioAt(1), 3: studioAt(3), 5: studioAt(5) };
      page.unmount();
      card(fin(sym));
      for (const h of [1, 3, 5] as const) {
        fireEvent.click(chip("rev", `${h}Y`));
        expect({ Revenue: value("rev"), "Net profit": value("np"), EPS: value("eps") }).toEqual(want[h]);
      }
    });
  }
});

describe("plans: exactly as before", () => {
  it("Free, the one-area plans and the combined plan: no forecast asked, the card as it was (past growth carried on)", () => {
    for (const plan of ["free", "mfetf", "equity", "combined"]) {
      st.plan = plan; st.asked = []; cleanup(); card();
      expect(st.asked.filter((a) => a.enabled)).toEqual([]);
      expect(screen.getByText("Arithmetic on past growth, not a forecast and not advice")).toBeTruthy();
      expect(document.querySelector('[data-measure="eps"]')).toBeNull();
      expect(screen.queryByRole("link", { name: /Forecast studio/ })).toBeNull();
    }
  });
  it("Gold: the server answers forecasts only for Platinum, so nothing is asked and the card is as it was (it showed nothing more before either)", () => {
    st.plan = "gold"; card();
    expect(st.asked.filter((a) => a.enabled)).toEqual([]);
    expect(screen.getAllByText(/^FY29 · At the 3-year rate \(FY23 to FY26\)$/)).toHaveLength(2);
    expect(document.body.textContent).not.toMatch(/EPS|Our statistical model/);
  });
  it("Platinum signed out: nothing asked; a 403 from the server: the card as it was, no model figure", () => {
    st.user = null; card();
    expect(st.asked.filter((a) => a.enabled)).toEqual([]);
    cleanup(); st.user = { id: 1 }; st.err = new ApiError(403, { status: "plan_required" }); card();
    expect(screen.getByText("Arithmetic on past growth, not a forecast and not advice")).toBeTruthy();
    expect(document.querySelector('[data-measure="eps"]')).toBeNull();
  });
});

describe("every blank says why", () => {
  it("while loading: a dash and 'Loading our statistical model…' in each half, never the old arithmetic", () => {
    st.loading = true; card();
    expect(screen.getByTestId("forecast-card").getAttribute("aria-busy")).toBe("true");
    expect(screen.getAllByText("Loading our statistical model…")).toHaveLength(3);
    expect(screen.getAllByText("—", { selector: "b" })).toHaveLength(3);
    expect(document.body.textContent).not.toMatch(/CAGR|₹/);
  });
  it("not stored yet (404) or any other error: the studio's reason, no figure", () => {
    st.err = new ApiError(404, { status: "not_ready" }); card();
    expect(screen.getAllByText("This company's report is not stored yet. Open its page once (it is prepared in about a minute), then come back.")).toHaveLength(3);
    cleanup(); st.err = new ApiError(500, {}); card();
    expect(screen.getAllByText("Could not load the estimate. Try again in a minute.")).toHaveLength(3);
    expect(document.body.textContent).not.toMatch(/₹/);
  });
  it("no EPS estimate (no share count): a dash, the API's reason, no caveat and no range; revenue and profit still show", () => {
    const fc = structuredClone(TCS) as unknown as Forecast2;
    fc.eps = { ...fc.eps!, annual: { available: false, reason: "No diluted share count is stored for the latest year, so EPS cannot be estimated.", points: [], history: fc.eps!.annual.history } };
    st.fc = fc; card();
    expect(value("eps")).toBe("—");
    expect(half("eps").querySelector(".fcst-y")!.textContent).toBe("No diluted share count is stored for the latest year, so EPS cannot be estimated.");
    expect(half("eps").querySelector(".fcst-e, .fcst-r")).toBeNull();
    expect(chip("eps", "3Y").textContent).toBe("3Y —");
    expect(half("rev").textContent).toContain("Middle figure ₹3.26 L Cr");
    expect(epsCaveat(buildStudio(fc))).toBeNull();
  });
  it("a loss at the latest year: the estimate shows, the rate says there is none", () => {
    const fc = structuredClone(TCS) as unknown as Forecast2;
    const h = fc.kinds.profit.annual.history!; h[h.length - 1] = { ...h[h.length - 1], value: -500 };
    const f = cardFigures(buildStudio(fc), 3).np;
    expect(f.rate).toBeNull(); expect(f.rateText).toBe("—");
    st.fc = fc; card();
    expect(half("np").textContent).not.toMatch(/% a year/); expect(half("np").querySelector(".fcst-y")!.textContent).toContain("in FY26");
  });
});

describe("describe, never advise", () => {
  it("no advice word anywhere on the card or in its (i), for a company and a bank", () => {
    for (const [sym, fx] of [["TCS", TCS], ["HDFCBANK", HDFCBANK]] as const) {
      cleanup(); st.fc = structuredClone(fx); card(fin(sym));
      const s = buildStudio(fx as unknown as Forecast2), i = modelInfo(s);
      expect(screen.getByTestId("forecast-card").textContent).not.toMatch(ADVICE);
      for (const h of [1, 3, 5]) expect(Object.values(cardFigures(s, h)).map((x) => [x.why, x.rangeWhy].join(" ")).join(" ")).not.toMatch(ADVICE);
      expect(`${i.what} ${i.read} ${epsCaveat(s)}`).not.toMatch(ADVICE);
      expect(i.read).toContain("Not a prediction or advice.");
    }
  });
});
