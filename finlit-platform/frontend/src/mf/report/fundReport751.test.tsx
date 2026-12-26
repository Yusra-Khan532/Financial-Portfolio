// @vitest-environment jsdom
// Task #751 (Chinmay Jain, the change spec), A2 and A3 on the fund report (/funds/<code>). Harness copied from fundReport546.test.tsx (same live-API fixtures).
// A2: in light mode the section bar takes the dark-mode bar colours through new --ui-t751-* tokens, only under :root:not([data-theme="dark"]), and every
// text colour on it passes 4.5:1. A3: the questions block is its own block after the nine sections and the disclaimer, not inside section 09.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UIProvider } from "../../lib/ui";

const S = vi.hoisted(() => ({ detail: null as null | Record<string, unknown>, facts: null as null | Record<string, unknown>, portfolio: null as null | Record<string, unknown>,
  score: null as null | Record<string, unknown>, hist: null as null | Record<string, unknown>, scoreWait: false, plan: null as null | string }));

vi.mock("../../lib/mf", async (orig) => ({ ...(await orig<typeof import("../../lib/mf")>()),
  useFundDetail: () => ({ data: S.detail, isLoading: !S.detail, error: null, refetch: () => {} }),
  useFundFacts: () => ({ data: S.facts ?? undefined, isLoading: false }),
  useFundPortfolio: () => ({ data: S.portfolio ?? undefined, isLoading: false, isError: false }),
  useFundFilters: () => ({ data: { categories: [] }, isError: false }),
  mfGet: async () => ({ items: [], total: 0, peers: {} }) }));
vi.mock("../../lib/mfScore", async (orig) => ({ ...(await orig<typeof import("../../lib/mfScore")>()),
  useFundScore: () => ({ data: S.score ?? undefined, isLoading: S.scoreWait }),
  useScores: () => ({ data: { locked: !!S.score?.locked, items: [], total: 0 } }) }));
vi.mock("../../lib/mfScoreUp", async (orig) => ({ ...(await orig<typeof import("../../lib/mfScoreUp")>()),
  useScoreHistory: () => ({ data: S.hist ?? undefined, isLoading: false }) }));
vi.mock("../../lib/mfSimilar", async (orig) => ({ ...(await orig<typeof import("../../lib/mfSimilar")>()),
  useSimilar: () => ({ data: { same: [], diff: [], basis: null, truncated: false }, loading: false, failed: false, retry: () => {} }) }));
vi.mock("../AumWatch", () => ({ AumWatchPanel: ({ code }: { code: number }) => <p>AUM watch for {code}</p>, AumAlert: () => null, useAumWatch: () => ({ isPending: false }) }));
vi.mock("../ScoreAlertButton", () => ({ ScoreAlertButton: () => <button type="button">Follow this score</button> }));
vi.mock("../../lib/fundWishlist", () => ({ WISH_MAX: 50, useFundWishlist: () => ({ has: () => false, toggle: () => "sign-in" }) }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "free", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }),
  useAuthMaybe: () => (S.plan ? { user: null, plan: S.plan } : null) }));

const { FundReportPage } = await import("./FundReport");

const R = (value: number | null, from: string | null, why: string | null = null) => ({ value, kind: "absolute", from, why });
const DETAIL = {
  code: 122639, name: "Parag Parikh Flexi Cap Fund", isin: "INF879O01027", isinReinvest: null, amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund",
  categoryGroup: "Equity Scheme", schemeType: "Open Ended", plan: "Direct", optionClass: "Growth", option: "Growth", active: true, nav: 96.3596, navDate: "2026-12-04",
  change: { abs: 0.2071, pct: 0.22, since: "2026-12-03" },
  returns: { "1m": R(5.43, "2026-11-04"), "6m": R(7.47, "2026-06-04"), "1y": R(1.49, "2025-12-04"), "3y": R(12.32, "2023-12-04"), "5y": R(12.51, "2021-12-03") },
  risk: { vol1y: { value: 10.01, why: null }, vol3y: { value: 10.03, why: null }, maxDrawdown: { value: -31.2, why: null, peak: "2020-02-13", trough: "2020-03-24", since: "2013-05-28" } },
  retDate: "2026-12-04", returnsNote: null,
  series: { "1Y": { t: ["2025-12-04", "2026-06-04", "2026-12-04"], v: [94.9, 90.1, 96.36] }, MAX: { t: ["2013-05-28", "2020-03-24", "2026-12-04"], v: [10, 18.2, 96.36] } },
  history: { source: "amfi", from: "2013-05-28", to: "2026-12-04", points: 3328, complete: true, note: null, earlier: null },
  family: [{ code: 122640, name: "Parag Parikh Flexi Cap Fund", plan: "Regular", optionClass: "Growth", option: "Growth", nav: 87.66, navDate: "2026-12-04", active: true },
    { code: 153965, name: "Parag Parikh Flexi Cap Fund", plan: "Regular", optionClass: "IDCW", option: "Monthly IDCW Payout", nav: 87.66, navDate: "2026-12-04", active: true }],
  growthReturns: null, growthReturnsWhy: null, sip: { "3y": { value: 7.42, why: null }, "5y": { value: 13.18, why: null }, asOf: "2026-12-04" },
  etfSymbol: null, dataDate: "2026-12-04", updatedAt: "2026-12-05T22:05:43+00:00", source: "AMFI (Association of Mutual Funds in India), official NAV files",
  disclaimer: "Information only. Not investment advice. Past returns do not guarantee future returns.", excludedAmcs: ["Zerodha"],
};
const FACTS = { code: 122639, order: [], facts: {
  aum: { value: "₹1,47,064 crore", asOf: "2026-09-30", source: "AMFI, average AUM scheme-wise", note: "Average over July - September 2026, all plans of the scheme together." },
  terRegular: { value: "1.29% a year", asOf: "2026-11-08", source: "AMFI, TER of mutual fund schemes" }, terDirect: { value: "0.68% a year", asOf: "2026-11-08", source: "AMFI, TER of mutual fund schemes" },
  exitLoad: { value: "10% of the units may be redeemed without any exit load from the date of allotment. Any redemption or switch-out in excess of the limit shall be subject to the following exit load: 2.00 % if the investment is redeemed on or before 365 days from the date of allotment of units.1.00 % if the investment is redeemed after 365 days but on or before 730 days from the date of allotment of units.No Exit Load will be charged if investment is redeemed after 730 days from the date of allotment of units", asOf: "2026-11-30", source: "AMFI scheme details" },
  benchmark: { value: "Nifty 500 TRI", asOf: "2026-12-03", source: "AMFI fund performance" },
  managers: { unavailable: "Fund managers are named in each scheme's factsheet (PDF); no free machine-readable official source was found, so none is shown." },
  riskometer: { value: "Very High", asOf: "2026-12-03", source: "AMFI fund performance" }, launchDate: { value: "2013-05-13", source: "AMFI scheme master" },
  minInvestment: { value: "1000", asOf: "2026-11-30", source: "AMFI scheme details" },
} };
const H = (name: string, isin: string, industry: string | null, assetClass: string, pct: number, prevPct: number | null, change: string, stockSymbol: string | null = null) =>
  ({ name, isin, industry, assetClass, pct, qty: null, valueLakh: pct * 1000, stockSymbol, prevPct, change });
const PORTFOLIO = {
  asOf: "2026-10-31", previousAsOf: "2026-09-30", source: "PPFAS Mutual Fund, monthly portfolio disclosure", sourceUrl: null,
  holdings: [H("HDFC Bank Limited", "INE040A01034", "Banks", "equity", 7.49, 7.75, "decreased", "HDFCBANK"), H("Power Grid Corporation of India Limited", "INE752E01010", "Power", "equity", 5.63, 5.6, "increased", "POWERGRID"),
    H("Netflix Inc", "US64110L1061", "Listed abroad", "equity", 3.06, null, "new"), H("Embassy Office Parks REIT", "INE041025011", null, "other", 2.35, 2.49, "decreased"),
    H("Canara Bank (18/12/2026)", "INE476A16F78", null, "debt", 0.29, 0.31, "decreased")],
  exited: [{ name: "Meta Platforms Registered Shares A", isin: "US30303M1027", prevPct: 2.83 }],
  summary: { count: 5, top10Pct: 18.82, assetSplit: { equity: 16.18, debt: 0.29, cash: 0, other: 2.35 }, industries: [{ industry: "Banks", pct: 7.49 }, { industry: "Power", pct: 5.63 }, { industry: "Listed abroad", pct: 3.06 }] },
};
const LOCKED = { locked: true, plan: "gold" };
const GOLD = {
  locked: false, code: 122639, plan: "Direct", final: 58.94, label: "Average", status: "RATED", reason: null, months: 63, runDate: "2026-12-06", method: "/methodology/mf-score",
  pillars: [{ key: "performance", name: "Performance", reading: "Weak", points: 42.5 }, { key: "risk", name: "Risk", reading: "Strong", points: 87.6 },
    { key: "cost", name: "Cost", reading: "Fair", points: 63.5 }, { key: "quality", name: "Quality", reading: "Weak", points: 41 }],
  rank: { rank: 14, of: 36, scope: "sub", percentile: 63, categoryLabel: "Flexi Cap", plan: "Direct" }, peers: { n: 35, text: "funds in the same category and plan" }, filled: { n: 0, of: 19 },
  reasons: { strengths: [{ id: "DD_RATIO", label: "Biggest fall against similar funds", text: "Its biggest month-end fall, 10.0%, is smaller than the similar-fund median of 16.4%." }], watchouts: [] },
  metrics: [{ id: "DOWN_CAPTURE", own: -1.6853, peer: -3.6488, state: "A" }, { id: "TOP10_CONC_REL", own: 50.49, peer: 35.8, state: "A" }],
  categoryMedian: { performance: "Weak", risk: "Fair", cost: "Fair", quality: "Strong", final: 54.5, n: 36, plan: "Direct", categoryLabel: "Flexi Cap" }, inherited: null,
};
const HIST = { locked: false, count: 2, firstDate: "2026-11-29", note: null, changes: null, points: [
  { date: "2026-11-29", week: "2026-11-23", final: 59.6, label: "Average", pillars: {}, pillarScores: { performance: 43, risk: 88, cost: 64, quality: 41 }, rank: 14, rankOf: 36 },
  { date: "2026-12-06", week: "2026-11-30", final: 58.9, label: "Average", pillars: {}, pillarScores: { performance: 42.5, risk: 87.6, cost: 63.5, quality: 41 }, rank: 14, rankOf: 36 }] };

const draw = (at = "/funds/122639") => render(
  <MemoryRouter initialEntries={[at]}><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
    <Routes><Route path="/funds/:id" element={<FundReportPage />} /></Routes>
  </UIProvider></QueryClientProvider></MemoryRouter>);
const ADVICE = /\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick)\b/i;
const set = (o: Partial<typeof S>) => { Object.assign(S, { detail: DETAIL, facts: FACTS, portfolio: PORTFOLIO, score: LOCKED, hist: null, scoreWait: false, plan: null }, o); };
afterEach(() => { cleanup(); Object.assign(S, { detail: null, facts: null, portfolio: null, score: null, hist: null }); });

const STY = join(__dirname, "..", "..", "styles");
const plain = (p: string) => readFileSync(join(STY, p), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const tok = (name: string) => { const m = plain("ui-tokens.css").match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`)); if (!m) throw new Error(name); return m[1]; };
const lum = (hex: string) => { const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

describe("task #751 A2: the section bar is dark in light mode", () => {
  it("every rule is light-mode only, scoped to .msr .msr-secbar, and only uses the new tokens", () => {
    const rules = plain("mfreport751.css").split("}").map((r) => r.trim()).filter((r) => r.includes("msr-secbar"));
    expect(rules.length).toBe(6);
    for (const r of rules) {
      expect(r.startsWith(':root:not([data-theme="dark"]) .msr .msr-secbar')).toBe(true);
      expect(r).not.toMatch(/#[0-9a-fA-F]{3,6}\b/);
      for (const v of r.match(/var\(--[\w-]+\)/g) ?? []) expect(v).toMatch(/^var\(--ui-t751-/);
    }
    // no size, place or sticking change: none of these properties is touched
    expect(rules.join(" ")).not.toMatch(/\b(height|padding|position|top|font-size|margin|display|width)\s*:/);
  });
  it("the shared bar rule and the dark theme are untouched (a variant, not a change to the shared rule)", () => {
    const base = plain("mfreport546.css");
    expect(base).toContain(".msr .msr-secbar { position: sticky; top: calc(var(--msr-top) + 8px); z-index: 10; display: flex; gap: 2px; overflow-x: auto; background: var(--msr-side);");
    expect(plain("mfreport751.css")).not.toMatch(/data-theme="dark"\]\s*\./);
  });
  it("every text colour on the dark bar passes 4.5:1, and the open pill shows apart from the bar", () => {
    const bar = tok("ui-t751-bar"), on = tok("ui-t751-on"), hov = tok("ui-t751-hover");
    expect(ratio(tok("ui-t751-t2"), bar)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("ui-t751-num"), bar)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("ui-t751-num"), on)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("ui-t751-t1"), on)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("ui-t751-t1"), hov)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("ui-t751-ring"), bar)).toBeGreaterThanOrEqual(3);
  });
  it("the page loads the A2 sheet after the report's own sheets", () => {
    const src = readFileSync(join(__dirname, "FundReport.tsx"), "utf8");
    expect(src.indexOf("mfreport751.css")).toBeGreaterThan(src.indexOf("mfreport660s.css"));
  });
});

describe("task #751 A3: the questions block sits at the foot of the page", () => {
  it("comes after section 09 and the disclaimer, outside every numbered section", () => {
    set({});
    const { container } = draw();
    const blk = container.querySelector(".msr-faqblk") as HTMLElement;
    expect(blk).toBeTruthy();
    expect(blk.closest(".msr-sec")).toBeNull();
    const all = Array.from(container.querySelectorAll("*"));
    const disc = container.querySelector(".msr-disc") as HTMLElement;
    expect(disc).toBeTruthy();
    expect(all.indexOf(blk)).toBeGreaterThan(all.indexOf(disc));
    expect(disc.contains(blk)).toBe(false);
    const secs = Array.from(container.querySelectorAll(".msr-sec"));
    for (const sec of secs) expect(all.indexOf(blk)).toBeGreaterThan(all.indexOf(sec));
    expect(within(blk).getByText(/^Questions about this page · \d+$/)).toBeTruthy();
    expect(container.querySelectorAll("#faq").length).toBe(1);
  });
  it("opens and shows the questions without advice words, for a Gold member too", () => {
    set({ score: GOLD, hist: HIST });
    const { container } = draw();
    const blk = container.querySelector(".msr-faqblk") as HTMLElement;
    const sum = blk.querySelector("button.pfq-tog") as HTMLElement;   // task #671: the line is a button beside its link, not a <summary>
    fireEvent.click(sum);
    expect(sum.getAttribute("aria-expanded")).toBe("true");
    expect(blk.textContent!.length).toBeGreaterThan(40);
    expect(blk.textContent).not.toMatch(ADVICE);
  });
});

describe("task #666: the header's buttons keep their places when the score's answer comes", () => {
  const lock = (o: Partial<typeof S>) => { set(o); const b = [...draw().container.querySelectorAll(".msr-actions button")].find((x) => x.textContent!.startsWith("Follow score"))!; const l = b.querySelector(".msr-lock"); return l && [l.textContent, l.classList.contains("room-kept"), l.getAttribute("aria-hidden")]; };
  it("the Gold mark's room is kept unseen while the score loads, then the real mark is there", () => {
    expect(lock({ score: null, scoreWait: true, plan: "basic" })).toEqual(["Gold", true, "true"]);
    cleanup();
    expect(lock({ plan: "basic" })).toEqual(["Gold", false, null]);
  });
  it("no room for a member whose plan has the score, and none for a fund with no score to follow", () => {
    expect(lock({ score: null, scoreWait: true, plan: "gold" })).toBeNull();
    cleanup();
    expect(lock({ score: null })).toBeNull();
  });
});
