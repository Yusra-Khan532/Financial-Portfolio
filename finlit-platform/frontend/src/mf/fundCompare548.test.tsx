// @vitest-environment jsdom
// Task #548: the /funds/compare?ids= page rebuilt to the team's design pack (FinLit-MF-Compare, design C), rendered whole from answers shaped like the live
// ones of 6 Dec 2026 (/api/mf/compare, /api/mf/scores, /api/mf/{code}/facts, /api/mf/{code}/portfolio). Each test builds its own page and query cache.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { settle } from "../testing/settle";

const ui = vi.hoisted(() => ({ gold: true }));
const api = vi.hoisted(() => ({ calls: [] as string[], answers: {} as Record<string, unknown>, compare: (_p: string): unknown => null }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: (p: string) => (p === "gold" ? ui.gold : true), toast: vi.fn(), theme: "light", upgrade: vi.fn() }), useIsGold: () => ui.gold }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async (path: string) => {
  api.calls.push(path);
  if (path.startsWith("/api/mf/compare")) return api.compare(path);
  const key = Object.keys(api.answers).sort((a, b) => b.length - a.length).find((k) => path.startsWith(k));
  if (!key) throw Object.assign(new Error("not mocked: " + path), { status: 404 });
  return structuredClone(api.answers[key]);
} }));
import { FundComparePage } from "../pages/Funds";

const ret = (value: number | null) => ({ value, kind: "absolute", from: "2025-12-04", why: value == null ? "Less than 5 years of NAV history." : null });
const fund = (code: number, name: string, amc: string, plan: string, r: (number | null)[], cat = "Equity Scheme - Flexi Cap Fund") => ({
  code, name, amc, category: cat, plan, option: "Growth", optionClass: "Growth", nav: 90.1, navDate: "2026-12-04", change: null, active: true,
  returns: { "1m": ret(r[0]), "6m": ret(r[1]), "1y": ret(r[2]), "3y": ret(r[3]), "5y": ret(r[4]) },
  risk: { vol1y: { value: 12, why: null }, vol3y: { value: 12.5, why: null }, maxDrawdown: { value: -35, why: null, peak: "2020-01-14", trough: "2020-03-23", since: "2015-07-23" } },
  history: { source: "amfi", from: "2015-07-23", note: null },
});
const F = {
  135106: fund(135106, "SBI Nifty 50 ETF", "SBI Mutual Fund", "Unspecified", [7.28, 10.5, -0.32, 8.66, 9.55], "Other Scheme - Other ETFs"),
  122639: fund(122639, "Parag Parikh Flexi Cap Fund", "PPFAS Mutual Fund", "Direct", [5.6, 7.9, 1.49, 12.3, 12.4]),
  108466: fund(108466, "ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)", "ICICI Prudential Mutual Fund", "Regular", [6.9, 9.1, -1.48, 13.8, 14.9], "Equity Scheme - Large Cap Fund"),
  121366: fund(121366, "ICICI Prudential Nifty 50 ETF", "ICICI Prudential Mutual Fund", "Unspecified", [7.3, 10.5, -0.3, 8.7, null], "Other Scheme - Other ETFs"),
} as Record<number, ReturnType<typeof fund>>;
const series = (code: number, end: number) => ({ code, t: ["2025-12-04", "2026-03-04", "2026-06-04", "2026-12-04"], v: [100, 96, 98, end] });
const item = (code: number, o: Record<string, unknown> = {}) => ({ code, symbol: null, plan: "Direct", group: "EQ-BROAD", final: null, label: null, status: null, reason: null, pillars: null, pillarScores: null, rank: null, rankOf: null, flags: [], confidence: null, ...o });
const SCORES = { locked: false, total: 2, runDate: "2026-12-06", items: [
  item(122639, { final: 58.9, label: "Average", status: "RATED", pillars: { performance: "Weak", risk: "Strong", cost: "Fair", quality: "Weak" }, pillarScores: { performance: 42.5, risk: 87.6, cost: 63.5, quality: 41 }, rank: 14, rankOf: 36 }),
  item(135106, { plan: "ETF", group: null, notOffered: true })] };
const LOCKED = { ...SCORES, locked: true, items: SCORES.items.map((i) => ({ ...i, final: null, label: null, pillars: null, pillarScores: null, rank: null, rankOf: null })) };
const facts = (d: string, r: string) => ({ code: 0, order: [], facts: { aum: { value: "₹1,47,064 crore", asOf: "2026-09-30", source: "AMFI" }, terDirect: { value: d + " a year", asOf: "2026-11-05" }, terRegular: { value: r + " a year", asOf: "2026-11-05" } } });
const h = (name: string, isin: string, pct: number) => ({ name, isin, pct, assetClass: "equity", stockSymbol: null, industry: null });
const pf = (holdings: unknown[]) => ({ asOf: "2026-10-31", source: "fund house, monthly portfolio", sourceUrl: null, holdings, exited: [], notes: [] });

function answers(scores: unknown = SCORES) {
  api.calls = [];
  api.answers = {
    "/api/mf/scores": scores,
    "/api/mf/135106/facts": facts("0.00%", "0.05%"), "/api/mf/122639/facts": facts("0.68%", "1.29%"), "/api/mf/108466/facts": facts("1.00%", "1.48%"), "/api/mf/121366/facts": facts("0.00%", "0.04%"),
    "/api/mf/135106/portfolio": pf([h("HDFC Bank", "INE040A01034", 13), h("ICICI Bank", "INE090A01021", 8.9)]),
    "/api/mf/122639/portfolio": pf([h("HDFC Bank", "INE040A01034", 7.49), h("Power Grid", "INE752E01010", 5.63)]),
    "/api/mf/108466/portfolio": pf([h("ICICI Bank", "INE090A01021", 9.37), h("HDFC Bank", "INE040A01034", 8.1)]),
    "/api/mf/121366/portfolio": { unavailable: "No portfolio is published for this scheme in the sources loaded." },
    "/api/mf/scores/history": { series: {} },
  };
}
// /api/mf/compare answers with the funds the URL asked for, in that order
function compareFor(path: string) {
  const ids = (new URLSearchParams(path.split("?")[1]).get("ids") || "").split(",").map(Number).filter((c) => F[c]);
  return { funds: ids.map((c) => F[c]), chart: { from: "2025-12-04", range: "1Y", series: ids.map((c, i) => series(c, [99.7, 101.5, 98.5, 99.7][i])) }, chartNote: null, notAvailable: null,
    dataDate: "2026-12-04", updatedAt: "2026-12-04T19:05:20+00:00", source: "AMFI (Association of Mutual Funds in India), official NAV files", disclaimer: "Information only.", excludedAmcs: [] };
}

function Where() { const l = useLocation(); return <output data-testid="where">{l.search}</output>; }
async function page(ids: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/funds/compare?ids=" + ids]}><Routes><Route path="/funds/compare" element={<><FundComparePage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await settle(4);
  await waitFor(() => expect(document.querySelector(".mfc-cm, .mfc-emptyc")).not.toBeNull());
}
const heads = () => [...document.querySelectorAll(".mfc-cm thead .mfc-chn")].map((e) => e.textContent);

beforeEach(() => {
  ui.gold = true; answers(); api.compare = compareFor;
  try { localStorage.clear(); } catch { /* none */ }
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("task #548: old ?ids= links keep working with 2, 3 and 4 funds", () => {
  it.each([
    ["122639,108466", ["Parag Parikh Flexi Cap", "ICICI Prudential Large Cap"]],
    ["135106,122639,108466", ["SBI Nifty 50 ETF", "Parag Parikh Flexi Cap", "ICICI Prudential Large Cap"]],
    ["135106,122639,108466,121366", ["SBI Nifty 50 ETF", "Parag Parikh Flexi Cap", "ICICI Prudential Large Cap", "ICICI Prudential Nifty 50 ETF"]],
  ])("ids=%s opens with every fund in the table, in the link's order", async (ids, names) => {
    await page(ids);
    await waitFor(() => expect(heads()).toEqual(names));
    expect(screen.getByRole("heading", { name: "Quick take" })).toBeTruthy();
  });
});

describe("task #548: first load as the pack draws it", () => {
  it("no chart open, every group closed, Growth of ₹100 closed; leads and group leads counted from the data", async () => {
    await page("135106,122639,108466,121366");
    await waitFor(() => expect(heads()).toHaveLength(4));
    expect(document.querySelector(".mfc-cpanel")).toBeNull();
    expect(document.querySelectorAll("tr.mfc-mr")).toHaveLength(0);
    expect([...document.querySelectorAll(".mfc-gtg")].map((b) => b.getAttribute("aria-expanded"))).toEqual(["false", "false", "false", "false", "false", "false"]);   // task #751 B1: Fund details is the sixth
    expect(document.querySelector(".mfc-leads")?.textContent).toMatch(/Leads on/);
    // a group opens its rows and the chart beside the table
    fireEvent.click(screen.getByRole("button", { name: /Returns/ }));
    await settle(2);
    expect(document.querySelectorAll("tr.mfc-mr").length).toBe(5);
    expect(document.querySelector(".mfc-cpanel")).not.toBeNull();
  });
  it("the disclaimer and the describe-only line stay; sources carry their dates", async () => {
    await page("122639,108466");
    await waitFor(() => expect(heads()).toHaveLength(2));
    expect(document.body.textContent).toMatch(/Information only/);
    expect(document.body.textContent).toMatch(/not a recommendation to buy, sell or switch/);
    expect(document.body.textContent).toMatch(/4 Dec 2026/);
  });
});

describe("task #548: plan gating", () => {
  it("below Gold the score shows a lock, never a number", async () => {
    ui.gold = false; answers(LOCKED);
    await page("135106,122639,108466,121366");
    await waitFor(() => expect(heads()).toHaveLength(4));
    const head = document.querySelector(".mfc-cm thead") as HTMLElement;
    expect(within(head).getAllByText("Gold").length).toBe(4);
    expect(head.textContent).not.toMatch(/58\.9/);
    expect(document.querySelector(".mfc-qlock")?.textContent).toBe("Gold plan");
  });
  it("Gold sees the score with one decimal and its band; an ETF says it has no score", async () => {
    await page("135106,122639");
    await waitFor(() => expect(heads()).toHaveLength(2));
    const head = document.querySelector(".mfc-cm thead") as HTMLElement;
    await waitFor(() => expect(head.textContent).toMatch(/58\.9/));
    expect(head.textContent).toMatch(/Average/);
    expect(head.textContent).toMatch(/No score/);
  });
});

describe("task #548: the empty state", () => {
  it("Remove all leaves an explained empty state with pairs to start from", async () => {
    await page("135106,122639,108466,121366");
    await waitFor(() => expect(heads()).toHaveLength(4));
    fireEvent.click(screen.getByRole("button", { name: "Remove all" }));
    await settle(2);
    expect(screen.getByRole("heading", { name: "Pick two schemes to start" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Compare all four" })).toBeTruthy();
    expect(new URLSearchParams(screen.getByTestId("where").textContent || "").get("ids")).toBe("");
    fireEvent.click(screen.getByRole("button", { name: "Compare all four" }));
    await settle(4);
    await waitFor(() => expect(heads()).toHaveLength(4));
  });
});
