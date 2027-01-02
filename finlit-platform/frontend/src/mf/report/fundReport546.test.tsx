// @vitest-environment jsdom
// Task #546: the mutual fund report page (/funds/<code>, opened from the Mutual Funds list and the MF screener), built to the FinLit-MF-Report pack.
// The site's hooks are replaced with real answers of the live API (PPFAS Flexi Cap, 4 Dec 2026), trimmed: the page must show the nine numbered sections,
// keep the Mutual Fund Score behind the Gold lock below Gold (never an estimate), show it in full for Gold, show the payout (IDCW) note, say why a blank
// is blank, keep the disclaimer and never use advice words.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UIProvider } from "../../lib/ui";

const S = vi.hoisted(() => ({ detail: null as null | Record<string, unknown>, facts: null as null | Record<string, unknown>, portfolio: null as null | Record<string, unknown>,
  score: null as null | Record<string, unknown>, hist: null as null | Record<string, unknown> }));

vi.mock("../../lib/mf", async (orig) => ({ ...(await orig<typeof import("../../lib/mf")>()),
  useFundDetail: () => ({ data: S.detail, isLoading: !S.detail, error: null, refetch: () => {} }),
  useFundFacts: () => ({ data: S.facts ?? undefined, isLoading: false }),
  useFundPortfolio: () => ({ data: S.portfolio ?? undefined, isLoading: false, isError: false }),
  useFundFilters: () => ({ data: { categories: [] }, isError: false }),
  mfGet: async () => ({ items: [], total: 0, peers: {} }) }));
vi.mock("../../lib/mfScore", async (orig) => ({ ...(await orig<typeof import("../../lib/mfScore")>()),
  useFundScore: () => ({ data: S.score, isLoading: false }),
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
  useAuthMaybe: () => null }));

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
const set = (o: Partial<typeof S>) => { Object.assign(S, { detail: DETAIL, facts: FACTS, portfolio: PORTFOLIO, score: LOCKED, hist: null }, o); };
afterEach(() => { cleanup(); Object.assign(S, { detail: null, facts: null, portfolio: null, score: null, hist: null }); });

describe("task #546: the mutual fund report", () => {
  it("has the header, the band, the nine numbered sections and the disclaimer; the AUM watch stays on the page", () => {
    set({});
    draw();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Parag Parikh Flexi Cap Fund");
    const bar = screen.getByRole("navigation", { name: "All sections" });
    expect(within(bar).getAllByRole("button").map((b) => b.textContent)).toEqual(["01Score", "02Trend", "03Returns", "04Risk", "05Cost", "06Holdings", "07Changes", "08Compare", "09Facts"]);
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual(expect.arrayContaining(["Mutual Fund Score", "What changed", "Returns", "Risk", "Cost and exit load",
      "What it invests in", "This month’s moves", "AMC and Non-AMC", "Fund facts and data", "Disclaimer"]));
    expect(screen.getByText("AUM watch for 122639")).toBeTruthy();
    expect(screen.getByText(/Past returns do not guarantee future returns/)).toBeTruthy();
    expect(screen.getAllByText(/Nifty 500 TRI/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Very High").length).toBeGreaterThan(0);
  });

  it("task #922: the heading and the tab title are the server's, and every other live plan is a link under them", () => {
    const plan = (code: number, words: string, active = true) => ({ code, name: DETAIL.name, plan: "Direct", optionClass: "IDCW", option: words, nav: 1, navDate: "2026-12-04", active, words });
    set({ detail: { ...DETAIL, heading: "Parag Parikh Flexi Cap Fund Direct Growth", pageTitle: "Parag Parikh Flexi Cap Fund Direct Growth NAV | FinLit",
      family: [...Array.from({ length: 7 }, (_, i) => plan(900 + i, `Direct ${i} IDCW`)), plan(910, "Regular IDCW"), plan(911, "Regular IDCW"), plan(912, ""), plan(913, "Direct Bonus", false)] } });
    draw();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Parag Parikh Flexi Cap Fund Direct Growth");
    expect(document.title).toBe("Parag Parikh Flexi Cap Fund Direct Growth NAV | FinLit");
    const nav = screen.getByRole("navigation", { name: "Other plans of this fund" });
    const links = Array.from(nav.querySelectorAll("a"));
    expect(links.map((a) => a.getAttribute("href"))).toEqual([900, 901, 902, 903, 904, 905, 906, 910, 911, 912].map((c) => `/funds/${c}`));
    expect(links.slice(6).map((a) => a.textContent)).toEqual(["Direct 6 IDCW", "Regular IDCW (910)", "Regular IDCW (911)", "Scheme code 912"]);
    expect(nav.querySelector("summary")!.textContent).toBe("Show 6 more");
  });

  it("below Gold the score is the Gold lock, never an estimate; the closed sections still show their key figure", () => {
    set({ score: LOCKED });
    const { container } = draw();
    expect(screen.getAllByText("It is never estimated: below Gold no score, part or rank is shown here.")[0]).toBeTruthy();
    expect(screen.getAllByRole("button", { name: "Tell me when Gold opens" })).toHaveLength(2);   // the score (01) and its history (02)
    expect(container.textContent).not.toMatch(/58\.9/);
    expect(container.querySelector("#s-cost .msr-peek")!.textContent).toBe("0.68% a year, exit load 2% then 1%");
    expect(container.querySelector("#s-risk .msr-peek")!.textContent).toMatch(/^Volatility 10\.03% a year$/);
  });

  it("for Gold: the score, its rank, the four parts against the median, and the weekly parts", () => {
    set({ score: GOLD, hist: HIST });
    const { container } = draw();
    const sec = container.querySelector("#s-score")!;
    expect(sec.textContent).toContain("Strong on risk, fair on cost, weak on performance and quality.");
    // task #660 L (SW-15): the score in whole numbers, as the badge shows it
    expect(sec.textContent).toContain("59 out of 100 is Average. It sits above the category median of 55.");
    expect(sec.textContent).toContain("14th of 36");
    expect(sec.querySelectorAll(".msr-q")).toHaveLength(4);
    expect(container.querySelector("#s-risk .msr-peek")!.textContent).toBe("Fell 46% as much as similar funds");
    expect(container.querySelector("#s-trend")!.textContent).toContain("Solid line is the total score. Dotted lines are the four parts.");
  });

  it("Open all opens every section with the disclosure's own counts, the exit-load steps and the reasons for blanks", () => {
    set({});
    const { container } = draw();
    fireEvent.click(screen.getByRole("button", { name: "Open all" }));
    for (const k of ["score", "trend", "returns", "risk", "cost", "portfolio", "moves", "compare", "facts"]) expect(container.querySelector(`[data-block="sec-${k}"]`), k).toBeTruthy();
    expect(container.querySelector("#s-portfolio")!.textContent).toContain("5 holdings. The 10 largest make up");
    expect(container.querySelector("#s-moves")!.textContent).toContain("Netflix came in and Meta Platforms went out.");
    expect(container.querySelector("#s-moves")!.textContent).toContain("Compared with 30 Sep 2026: 1 new, 1 exited, 1 increased, 3 decreased.");
    const cost = container.querySelector("#s-cost")!.textContent!;
    expect(cost).toContain("in the first year");
    expect(cost).toContain("in the second year");
    expect(cost).toContain("₹610");
    expect(container.querySelector("#s-facts")!.textContent).toContain("Not in our data yet: fund managers are named in each scheme's factsheet");
    expect(container.textContent).not.toMatch(ADVICE);
    // task #530 (team, 6 Dec 2026): XIRR only in the MF portfolio, so no SIP return here even though the server sends one (7.42 / 13.18 above)
    expect(container.textContent).not.toMatch(/XIRR|SIP|7\.42|13\.18/);
  });

  it("task #913: every plan of the fund shows its own NAV with its day, or says that none is on file", () => {
    set({ detail: { ...DETAIL, family: DETAIL.family.map((x, i) => (i === 0 ? x : { ...x, nav: null, navDate: null })) } });
    const { container } = draw();
    fireEvent.click(screen.getByRole("button", { name: "Open all" }));
    const fold = [...container.querySelectorAll<HTMLDetailsElement>("#s-compare details")].find((x) => /payout \(IDCW\) plan/.test(x.querySelector("summary")!.textContent!))!;
    fold.open = true; fireEvent(fold, new Event("toggle"));   // the payout plans sit in a fold of their own
    const rows = [...container.querySelectorAll("#s-compare .msr-arow:not(.head) .msr-nm")].map((x) => x.textContent!);
    const of = (name: string) => rows.find((x) => x.startsWith(name))!;
    expect(of("Regular, Growth")).toMatch(/NAV ₹87\.66, 4 Dec 2026$/);
    expect(of("Direct, Growth")).toMatch(/NAV ₹96\.3596, 4 Dec 2026$/);
    expect(of("Regular, Monthly IDCW Payout")).toMatch(/NAV not on file$/);
    expect(rows.filter((x) => x.includes("NAV")).length).toBe(DETAIL.family.length + 1);   // the other fund houses' rows carry none
  });

  it("a payout (IDCW) option says so once and points to its Growth option", () => {
    set({ detail: { ...DETAIL, code: 153965, plan: "Regular", optionClass: "IDCW", option: "Monthly IDCW Payout", isin: null, isinReinvest: "INF879O01324", sip: null,
      growthReturns: { code: 122640, r1y: 0.87, r3y: 11.58, r5y: 11.65 }, family: [{ code: 122640, name: "Parag Parikh Flexi Cap Fund", plan: "Regular", optionClass: "Growth", option: "Growth", nav: 87.66, navDate: "2026-12-04", active: true }] } });
    const { container } = draw("/funds/153965");
    expect(container.textContent).toContain("You are viewing a payout (IDCW) option.");
    const links = screen.getAllByRole("link", { name: "See the Growth option" });
    expect(links[0].getAttribute("href")).toBe("/funds/122640");
    expect(container.querySelector("#s-returns .msr-peek")!.textContent).toMatch(/^Growth option: 1 year \+0\.87%/);
    expect(container.textContent).toContain("Reinvestment ISIN INF879O01324");
  });

  it("a blank says why: no facts and no disclosure on file", () => {
    set({ facts: { code: 122639, order: [], facts: {} }, portfolio: { unavailable: "This fund house's monthly portfolio is not loaded yet." } });
    const { container } = draw();
    expect(container.querySelector("#s-portfolio")!.textContent).toContain("This fund house's monthly portfolio is not loaded yet.");
    expect(container.querySelector(".msr-bgrid")!.textContent).toContain("no figure");
  });
});
