// @vitest-environment jsdom
// Task #492: the redesigned /funds/compare?ids= page, rendered whole from answers shaped like the live ones of 3 Dec 2026 (/api/mf/compare, /api/mf/scores,
// /api/mf/{code}/facts, /api/mf/{code}/portfolio). Every test builds its own page with its own query cache, so no other file's data or order matters.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { settle } from "../testing/settle";

const ui = vi.hoisted(() => ({ gold: true, toast: vi.fn() }));
const api = vi.hoisted(() => ({ calls: [] as string[], answers: {} as Record<string, unknown> }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: (p: string) => (p === "gold" ? ui.gold : true), toast: ui.toast, theme: "light", upgrade: vi.fn() }), useIsGold: () => ui.gold }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async (path: string) => {
  api.calls.push(path);
  const key = Object.keys(api.answers).find((k) => path.startsWith(k));
  if (!key) throw Object.assign(new Error("not mocked: " + path), { status: 404 });
  return structuredClone(api.answers[key]);
} }));
import { FundComparePage } from "../pages/Funds";
import { Ring } from "./compare492/Score";
import { TIPS } from "./compare492/tips";
import { FAQ, STEPS } from "./compare492/Sections";
import { ADVICE_WORDS } from "../lib/fundCompare492";
import { RETURN_LABELS } from "../lib/mf";

const ret = (value: number | null, kind: "absolute" | "cagr" = "absolute", why: string | null = null) => ({ value, kind, from: "2025-12-02", why });
const fund = (code: number, name: string, amc: string, category: string, plan: string, o: Record<string, unknown> = {}) => ({
  code, name, amc, category, plan, option: "Growth", optionClass: "Growth", nav: 96.5098, navDate: "2026-12-02", change: { abs: -0.93, pct: -0.96, since: "2026-12-01" }, active: true,
  returns: { "1m": ret(7.54), "6m": ret(7.49), "1y": ret(1.85), "3y": ret(12.81, "cagr"), "5y": ret(12.53, "cagr") },
  risk: { vol1y: { value: 10, why: null }, vol3y: { value: 10.05, why: null }, maxDrawdown: { value: -31.2, why: null, peak: "2020-02-13", trough: "2020-03-24", since: "2013-05-28" } },
  retDate: "2026-12-02", history: { source: "amfi", from: "2013-05-28", note: null }, ...o,
});
const PPFAS = fund(122639, "Parag Parikh Flexi Cap Fund", "PPFAS Mutual Fund", "Equity Scheme - Flexi Cap Fund", "Direct");
const SBI = fund(135106, "SBI Nifty 50 ETF", "SBI Mutual Fund", "Other Scheme - Other ETFs", "Unspecified", {
  returns: { "1m": ret(7.75), "6m": ret(10.33), "1y": ret(-0.34), "3y": ret(9.31, "cagr"), "5y": ret(9.52, "cagr") },
  risk: { vol1y: { value: 11.4, why: null }, vol3y: { value: 11.9, why: null }, maxDrawdown: { value: -38.2, why: null, peak: "2020-01-14", trough: "2020-03-23", since: "2015-07-21" } } });
const ICICI_IDCW = fund(108467, "ICICI Prudential Large Cap Fund", "ICICI Prudential Mutual Fund", "Equity Scheme - Large Cap Fund", "Regular", {
  option: "IDCW", optionClass: "IDCW", returns: { "1m": ret(null), "6m": ret(null), "1y": ret(null, "absolute", "IDCW payouts change the NAV."), "3y": ret(null), "5y": ret(null, "cagr", "IDCW payouts change the NAV.") },
  growthReturns: { code: 108466, name: "ICICI Prudential Large Cap Fund", r1y: -1.39, r5y: 14.2 },
  risk: { vol1y: { value: 11, why: null }, vol3y: { value: null, why: "Less than 3 years of NAV history." }, maxDrawdown: { value: -35.4, why: null, peak: "2020-01-17", trough: "2020-03-23", since: "2008-05-23" } } });
const series = (code: number, end: number) => ({ code, t: ["2025-12-03", "2026-03-03", "2026-06-03", "2026-12-03"], v: [100, 96, 98, end] });
const compare = (funds: unknown[]) => ({ funds, chart: { from: "2025-12-03", range: "1Y", series: (funds as { code: number }[]).map((f, i) => series(f.code, [99.66, 101.85, 98.61, 99.68][i])) },
  chartNote: null, notAvailable: null, dataDate: "2026-12-03", updatedAt: "2026-12-03T19:05:20+00:00", source: "AMFI (Association of Mutual Funds in India), official NAV files", disclaimer: "Information only.", excludedAmcs: [] });
const item = (code: number, o: Record<string, unknown> = {}) => ({ code, symbol: null, plan: "Direct", group: "EQ-BROAD", final: null, label: null, status: null, reason: null, pillars: null, pillarScores: null,
  rank: null, rankOf: null, rankScope: null, percentile: null, flags: [], confidence: null, category: null, ...o });
const SCORES = { locked: false, total: 3, runDate: "2026-12-04", items: [
  item(122639, { final: 59.1, label: "Average", status: "RATED", pillars: { performance: "Weak", risk: "Strong", cost: "Fair", quality: "Weak" }, pillarScores: { performance: 42.9, risk: 87.8, cost: 63.5, quality: 41 }, rank: 14, rankOf: 36 }),
  item(135106, { plan: "ETF", group: null, notOffered: true }), item(108467, { plan: "Regular", group: "EQ-LARGE" })] };
const LOCKED = { ...SCORES, locked: true, items: SCORES.items.map((i) => ({ ...i, final: null, label: null, pillars: null, pillarScores: null, rank: null, rankOf: null })) };
const h = (name: string, isin: string, pct: number, stockSymbol: string | null = null) => ({ name, isin, pct, assetClass: "equity", stockSymbol, industry: null, qty: null, valueLakh: null, prevPct: null, change: null });
const pf = (source: string, holdings: unknown[]) => ({ asOf: "2026-10-31", previousAsOf: "2026-09-30", source, sourceUrl: "https://example.org/portfolio.xls", holdings, exited: [], summary: null, notes: [], netAssetsLakh: null });
const FACTS = (direct: string, regular: string) => ({ code: 0, order: ["aum", "terDirect", "terRegular"], facts: { aum: { value: "₹1,47,064 crore", asOf: "2026-09-30", source: "AMFI" }, terDirect: { value: direct + " a year" }, terRegular: { value: regular + " a year" } } });

function answers(o: { scores?: unknown; funds?: unknown[] } = {}) {
  api.calls = [];
  api.answers = {
    "/api/mf/compare": compare(o.funds ?? [SBI, PPFAS, ICICI_IDCW]),
    "/api/mf/scores": o.scores ?? SCORES,
    "/api/mf/122639/facts": FACTS("0.68%", "1.29%"), "/api/mf/135106/facts": FACTS("0.00%", "0.05%"), "/api/mf/108467/facts": FACTS("0.85%", "1.64%"),
    "/api/mf/122639/portfolio": pf("PPFAS Mutual Fund, monthly portfolio disclosure", [h("HDFC Bank Limited", "INE040A01034", 7.49, "HDFCBANK"), h("ICICI Bank Limited", "INE090A01021", 5.2), h("HDFC Bank NCD", "INE040A08AB1", 0.5), h("Coal India Limited", "INE522F01014", 4.95)]),
    "/api/mf/135106/portfolio": pf("SBI Mutual Fund, monthly portfolio disclosure", [h("HDFC Bank Ltd", "INE040A01034", 12.9), h("ICICI Bank Ltd", "INE090A01021", 8.1), h("Reliance Industries Ltd", "INE002A01018", 8.6), h("HDFC Bank NCD", "INE040A08AB1", 0.3)]),
    "/api/mf/108467/portfolio": { unavailable: "This fund house's portfolio file is not read on FinLit yet." },
    "/api/mf?": { items: [{ code: 120586, name: "ICICI Prudential Bluechip Direct", amc: "ICICI Prudential Mutual Fund", category: "Equity Scheme - Large Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth" }], total: 1, page: 1, size: 25 },
  };
}

function Where() { const l = useLocation(); return <output data-testid="where">{l.search}</output>; }
async function page(ids: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/funds/compare?ids=" + ids]}><Routes><Route path="/funds/compare" element={<><FundComparePage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await settle(4);
}
const where = () => new URLSearchParams(screen.getByTestId("where").textContent || "").get("ids");

beforeEach(() => {
  ui.gold = true; ui.toast.mockClear(); answers();
  try { localStorage.clear(); } catch { /* none */ }
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  Object.assign(navigator, { clipboard: { writeText: vi.fn(async () => {}) } });
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("1-2. order, hero and how to use", () => {
  it("the sections come in the brief's order", async () => {
    await page("135106,122639,108467");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Compare mutual funds beyond returns.");
    expect(screen.getAllByRole("heading", { level: 2 }).map((x) => x.childNodes[0].textContent?.trim())).toEqual([
      "Schemes to compare", "Comparison overview", "Mutual Fund Score", "Growth of ₹100", "Portfolio overlap & diversification", "Detailed comparison", "Methodology & education", "Frequently asked questions",
    ]);
  });

  it("the hero: eyebrow, title, description, quick links incl. SIP Calculator, and Import my mutual funds", async () => {
    await page("135106,122639");
    const hero = document.querySelector(".fcx-hero") as HTMLElement;
    expect(hero.textContent).toContain("Mutual funds · side by side");
    expect(hero.textContent).toContain("Understand performance, risk, consistency and fund quality in one place.");
    const links = within(hero).getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(links).toEqual(expect.arrayContaining(["/fund-score-screener", "/funds/compare", "/etfs", "/sip-calculator", "/mf-portfolio?tab=import"]));
    expect(within(hero).getByRole("link", { name: /Import my mutual funds/ }).getAttribute("href")).toBe("/mf-portfolio?tab=import");
  });

  it("what is this & how to use: five steps, open at first, and it stays closed once closed", async () => {
    await page("135106,122639");
    const d = document.querySelector("details.fcx-howto") as HTMLDetailsElement;
    expect(d.open).toBe(true);
    expect([...d.querySelectorAll(".fcx-steps li")].map((li) => [li.querySelector(".fcx-st-t")!.textContent, li.querySelector(".fcx-st-x")!.textContent])).toEqual([
      ["Choose funds", "Select up to four mutual funds or ETFs."], ["See performance", "Compare their historical performance."], ["Check the risk", "Understand their risk and volatility."],
      ["Read the scores", "Explore their Mutual Fund Scores."], ["Dig into details", "Examine detailed financial metrics."],
    ]);
    expect(STEPS).toHaveLength(5);
    d.open = false; fireEvent(d, new Event("toggle"));
    expect(localStorage.getItem("fcx-howto-closed")).toBe("1");
    cleanup();
    await page("135106,122639");
    expect((document.querySelector("details.fcx-howto") as HTMLDetailsElement).open).toBe(false);
  });
});

describe("3. the schemes", () => {
  it("each card: its place, full name, fund house, category and plan; empty slots offer to add one", async () => {
    await page("135106,122639");
    const cards = [...document.querySelectorAll(".fcx-slot:not(.fcx-free)")] as HTMLElement[];
    expect(cards.map((c) => [c.querySelector(".fcx-slot-k")!.textContent, c.querySelector(".fcx-slot-nm")!.textContent])).toEqual([["Scheme 1", "SBI Nifty 50 ETF"], ["Scheme 2", "Parag Parikh Flexi Cap Fund"]]);
    expect(cards[1].querySelector(".fcx-slot-meta")!.textContent).toMatch(/^PPFAS · Flexi Cap Fund · Direct/);
    expect(screen.getAllByRole("button", { name: /Add a scheme/ })).toHaveLength(2);
    expect(screen.getByLabelText("2 of 4 schemes selected")).toBeTruthy();
  });

  it("four schemes at most: the search is closed and says why", async () => {
    answers({ funds: [SBI, PPFAS, ICICI_IDCW, fund(120586, "ICICI Prudential Nifty 50 ETF", "ICICI Prudential Mutual Fund", "Other Scheme - Other ETFs", "Unspecified")] });
    await page("135106,122639,108467,120586");
    const box = screen.getByRole("searchbox") as HTMLInputElement;
    expect(box.disabled).toBe(true);
    expect(box.placeholder).toBe("Maximum of 4 schemes reached");
    expect(screen.getByText(/You are comparing the most schemes this page can show \(4\)/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Add a scheme/ })).toBeNull();
  });

  it("remove and add change the address and say so (toast and a polite live line)", async () => {
    await page("135106,122639,108467");
    fireEvent.click(screen.getByRole("button", { name: "Remove SBI Nifty 50 ETF" }));
    await settle();
    expect(where()).toBe("122639,108467");
    expect(ui.toast).toHaveBeenCalledWith("Removed SBI Nifty 50 ETF from the comparison.");
    expect(document.querySelector('[aria-live="polite"]')!.textContent).toBe("Removed SBI Nifty 50 ETF from the comparison.");
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "icici bluechip" } });
    await act(async () => { await new Promise((r) => setTimeout(r, 350)); });
    await settle();
    const res = screen.getByRole("list", { name: "Matching schemes" });
    expect(res.textContent).toContain("ICICI Prudential · Large Cap Fund");
    fireEvent.click(within(res).getByRole("button", { name: "Add" }));
    await settle();
    expect(where()).toBe("122639,108467,120586");
    expect(ui.toast).toHaveBeenLastCalledWith("Added ICICI Prudential Bluechip Direct to the comparison.");
  });
});

describe("4. the overview", () => {
  it("four tiles from the page's own figures; a figure a scheme lacks is named with its reason", async () => {
    await page("135106,122639,108467");
    const tiles = [...document.querySelectorAll(".fcx-kpi")] as HTMLElement[];
    expect(tiles.map((t) => [t.dataset.k, t.querySelector(".fcx-kv")!.textContent, t.querySelector(".fcx-kf")?.textContent])).toEqual([
      ["ret1y", "+1.85%", "Parag Parikh Flexi Cap Fund"], ["vol3y", "10.05%", "Parag Parikh Flexi Cap Fund"], ["fall", "−31.20%", "Parag Parikh Flexi Cap Fund"], ["score", "59.1 / 100", "Parag Parikh Flexi Cap Fund"],
    ]);
    expect(tiles[0].querySelector(".fcx-km")!.textContent).toBe("Not counted: ICICI Prudential Large Cap Fund (IDCW payouts change the NAV).");
    expect(tiles[1].querySelector(".fcx-km")!.textContent).toBe("Not counted: ICICI Prudential Large Cap Fund (Less than 3 years of NAV history).");
    expect(tiles[3].querySelector(".fcx-km")!.textContent).toBe("No score: SBI Nifty 50 ETF, ICICI Prudential Large Cap Fund. The reasons are in the score cards below.");
    expect(screen.getByText(/These are highlights of past data, not recommendations\./)).toBeTruthy();
  });

  it("task #518: each tile lists the other compared schemes in its own order under the named one, so no tile has an empty middle", async () => {
    await page("135106,122639,108467");
    const tiles = [...document.querySelectorAll(".fcx-kpi")] as HTMLElement[];
    const rows = (t: HTMLElement) => [...t.querySelectorAll(".fcx-kr li")].map((li) => li.textContent);
    expect(rows(tiles[0])).toEqual(["SBI Nifty 50 ETF−0.34%"]);                 // the IDCW option has no 1-year return: it stays in "Not counted", with its reason
    expect(rows(tiles[1])).toEqual(["SBI Nifty 50 ETF11.90%"]);
    expect(rows(tiles[2])).toEqual(["ICICI Prudential Large Cap Fund−35.40%", "SBI Nifty 50 ETF−38.20%"]);   // smallest fall first
    expect(tiles[3].querySelector(".fcx-kr")).toBeNull();                          // no other scheme has a score: the "No score" line names them
    expect(tiles[2].querySelector(".fcx-kr")!.getAttribute("aria-label")).toBe("The other compared schemes, smallest fall first");
    // the list sits between the named scheme and the note, and the note keeps its place at the foot of the tile
    expect([...tiles[2].children].map((c) => c.className)).toEqual(["fcx-kt", "fcx-kv fcx-neg", "fcx-kf", "fcx-kr", "fcx-kn"]);
  });

  it("task #518: without the plan the score tile lists every compared scheme with a lock and no figure", async () => {
    ui.gold = false; answers({ scores: LOCKED });
    await page("135106,122639,108467");
    const t = document.querySelector('.fcx-kpi[data-k="score"]') as HTMLElement;
    expect(t.querySelector(".fcx-kv")!.textContent).toContain("Gold plan");
    expect([...t.querySelectorAll(".fcx-kr li")].map((li) => li.textContent)).toEqual(["SBI Nifty 50 ETFScore in the Gold plan", "Parag Parikh Flexi Cap FundScore in the Gold plan", "ICICI Prudential Large Cap FundScore in the Gold plan"]);
    expect(t.textContent).not.toMatch(/59\.1/);
  });

  it("task #518: the list's style is scoped to the overview tiles and the note stays at the foot", () => {
    const css = readFileSync(join(process.cwd(), "src/styles/fundcompare492.css"), "utf8");
    expect(css).toMatch(/\.fcx \.fcx-kpi \.fcx-kr \{ list-style: none;[^}]*border-top: 1px dashed var\(--fcx-line\); display: grid;/);
    expect(css).toMatch(/\.fcx \.fcx-kpi \.fcx-kn \{[^}]*margin-top: auto; \}/);
    for (const line of css.split("\n").filter((l) => /\.fcx-kr\b/.test(l))) expect(line.trim().startsWith(".fcx .fcx-kpi .fcx-kr")).toBe(true);
  });

  it("no advice or winner words anywhere on the page, its tips or its questions", async () => {
    await page("135106,122639,108467");
    for (const d of document.querySelectorAll("details")) (d as HTMLDetailsElement).open = true;
    expect(document.body.textContent).not.toMatch(ADVICE_WORDS);
    for (const t of Object.values(TIPS)) expect(`${t.label} ${t.what} ${t.eg ?? ""}`).not.toMatch(ADVICE_WORDS);
    for (const f of FAQ) expect(f.q).not.toMatch(ADVICE_WORDS);
  });
});

describe("5. the Mutual Fund Score", () => {
  it("Gold: a scored scheme's ring, label, rank and four parts; an ETF and an unscored scheme say No score with the reason, never 0", async () => {
    await page("135106,122639,108467");
    const cards = [...document.querySelectorAll(".fcx-scard")] as HTMLElement[];
    expect(cards[1].querySelector(".fcx-ring")!.getAttribute("aria-label")).toBe("Score 59.1 out of 100: Average");
    expect(cards[1].textContent).toContain("14 of 36 in its category");
    expect([...cards[1].querySelectorAll(".fcx-parts li")].map((li) => li.textContent)).toEqual(["Performance42.9Weak", "Risk87.8Strong", "Cost63.5Fair", "Quality41.0Weak"]);
    expect(cards[0].querySelector(".fcx-ring")!.getAttribute("aria-label")).toBe("No score");
    expect(cards[0].textContent).toContain("No score. The score is not given for exchange-traded funds.");
    expect(cards[2].textContent).toContain("No score. No score is stored for this scheme yet.");
    expect(cards[0].textContent).not.toMatch(/\b0\.0\b/);
  });

  it("a real 0 is drawn as 0.0, unlike a missing score", () => {
    render(<><Ring v={0} locked={false} label="Weak" /><Ring v={null} locked={false} label={null} /></>);
    const [zero, none] = screen.getAllByRole("img");
    expect(zero.getAttribute("aria-label")).toBe("Score 0.0 out of 100: Weak");
    expect(zero.textContent).toContain("0.0");
    expect(none.getAttribute("aria-label")).toBe("No score");
    expect(none.textContent).not.toContain("0.0");
  });

  it("below Gold every card, the overview tile and the table are locked and no score is shown", async () => {
    ui.gold = false; answers({ scores: LOCKED });
    await page("135106,122639");
    expect(screen.getAllByRole("img", { name: "Score locked: part of the Gold plan" })).toHaveLength(2);
    expect(document.querySelector('.fcx-kpi[data-k="score"]')!.textContent).toContain("Gold plan");
    expect(document.body.textContent).not.toContain("59.1");
    expect(screen.getAllByText("Locked: Gold plan").length).toBeGreaterThanOrEqual(2);
  });

  it("“What does this score mean?” opens and closes the explanation, which says a higher score is no guarantee and No score is not 0", async () => {
    await page("135106,122639");
    const b = screen.getByRole("button", { name: /What does this score mean\?/ });
    const panel = document.getElementById(b.getAttribute("aria-controls")!)!;
    expect(b.getAttribute("aria-expanded")).toBe("true");
    expect(panel.textContent).toContain("A higher score does not guarantee better future returns.");
    expect(panel.textContent).toContain("it is not the same as a score of 0");
    fireEvent.click(b);
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(panel.hidden).toBe(true);
  });
});

describe("6. growth of ₹100", () => {
  it("the brief's sentence, the range buttons, and a legend that highlights one line", async () => {
    await page("135106,122639");
    expect(screen.getByText("Each scheme starts at ₹100 on the selected starting date. The chart shows how its value would have changed over the same period.")).toBeTruthy();
    expect(screen.getByRole("group", { name: "Chart range" }).querySelector('[aria-pressed="true"]')!.textContent).toBe("1Y");
    const legend = screen.getByRole("list", { name: /Lines: press one to highlight it/ });
    const [first, second] = within(legend).getAllByRole("button");
    expect(second.textContent).toBe("Parag Parikh Flexi Cap Fund₹100 → ₹101.9 (+1.85%)");
    fireEvent.click(second);
    expect(second.getAttribute("aria-pressed")).toBe("true");
    expect(first.getAttribute("aria-pressed")).toBe("false");
    const lines = [...document.querySelectorAll(".fcx-line")];
    expect(lines.map((l) => l.classList.contains("fcx-on") ? "on" : l.classList.contains("fcx-off") ? "off" : "")).toEqual(["off", "on"]);
  });
});

describe("7. the detailed table", () => {
  it("five groups, and every row of the earlier table is still there", async () => {
    await page("135106,122639,108467");
    const t = document.querySelector("table.fcx-table") as HTMLTableElement;
    expect([...t.querySelectorAll(".fcx-gh th")].map((x) => x.textContent)).toEqual(["Fund details", "Historical returns", "Risk and volatility", "Fund quality", "Costs and fund size"]);
    const rows = [...t.querySelectorAll("tbody th[scope=row]")].map((x) => x.querySelector(".fcx-rl")!.childNodes[0].textContent);
    for (const label of ["Fund house", "Category", "Plan and option", "Latest NAV", "NAV history", RETURN_LABELS.d1, RETURN_LABELS.y1, RETURN_LABELS.y5, "Volatility 1 year", "Volatility 3 years", "Largest fall",
      "Score (0 to 100)", "Performance", "Risk", "Cost", "Quality", "Rank in its category", "Expense ratio, a year (this plan)", "Fund size (AUM)"]) expect(rows, label).toContain(label);
    const terRow = [...t.querySelectorAll("tr")].find((r) => r.textContent?.startsWith("Expense ratio"))!;
    expect([...terRow.querySelectorAll("td")].map((c) => c.textContent)).toEqual(["0.05%", "0.68%", "1.64%"]);   // ETF: the one AMFI lists (as Regular); a Direct plan its Direct; a Regular plan its Regular
  });

  it("an IDCW option's Growth-option return is upright with no G (task #519 reopened), explained once in words; no figure is in italics", async () => {
    await page("135106,122639,108467");
    const y1 = [...document.querySelectorAll("tr")].find((r) => r.querySelector("th")?.textContent?.startsWith("1 year"))!;
    const cell = y1.querySelectorAll("td")[2];
    expect(cell.querySelector(".mf-gmark, .mf-gfig, sup")).toBeNull();   // task #519 reopened: no small G
    expect(cell.querySelector(".mf-grf")!.textContent).toMatch(/^[+−-]?\d/);   // the figure itself is still shown
    expect(cell.textContent).toContain("Growth option's returns");   // the sr-only label
    expect(cell.querySelector(".mf-gr, em, i")).toBeNull();
    expect(document.querySelector(".fcx-gnote")!.textContent).toBe("On an IDCW (payout) option, the returns shown are the same plan's Growth option's, before payouts, because payouts change an IDCW option's own NAV.");
    expect(document.querySelector(".fcx")!.textContent).not.toMatch(/\d%?G\b|\bG after/);
    expect(document.querySelectorAll(".fcx-gnote")).toHaveLength(1);
    expect(document.querySelector(".fcx-table em")).toBeNull();
    const css = readFileSync(join(process.cwd(), "src/styles/fundcompare492.css"), "utf8");
    expect(css).toMatch(/\.fcx :is\(em, i, cite, var, address, dfn, \.mf-gr, \.mfs-inh\) \{ font-style: normal; \}/);
    expect(css).not.toMatch(/font-style:\s*italic/);
    expect(css).toMatch(/\.fcx \.fcx-tw \{ position: relative; overflow-x: auto;/);   // the hidden labels of locked cells stay inside the scroll box (390 px, below Gold)
  });
});

describe("8. methodology and questions", () => {
  it("methodology folds and five questions, each closed at first and opening on a click", async () => {
    await page("135106,122639");
    const method = document.getElementById("fcx-method")!;
    expect([...method.querySelectorAll("summary")].map((s) => s.textContent)).toEqual(["Scoring methodology", "Data sources", "How the ₹100 chart is calculated", "Disclaimers"]);
    const faq = document.getElementById("fcx-faq")!;
    const folds = [...faq.querySelectorAll("details")] as HTMLDetailsElement[];
    expect(folds).toHaveLength(5);
    expect(folds.every((d) => !d.open)).toBe(true);
    fireEvent.click(folds[0].querySelector("summary")!);
    expect(folds[0].open).toBe(true);
  });
});

describe("9. stocks held in common (task #491's section, in this layout)", () => {
  const sec = () => screen.getByRole("region", { name: "Portfolio Overlap & Diversification" });
  const ready = () => waitFor(() => expect(sec().getAttribute("aria-busy")).toBe("false"));

  it("sits under the ₹100 chart and before the detailed table, under the page's own heading", async () => {
    await page("135106,122639,108467");
    const ids = [...document.querySelectorAll(".fcx-body > section[id]")].map((x) => x.id);
    expect(ids.slice(ids.indexOf("fcx-chart"), ids.indexOf("fcx-table") + 1)).toEqual(["fcx-chart", "fcx-overlap", "fcx-table"]);
    expect(document.getElementById("fcx-overlap")!.contains(sec())).toBe(true);
  });

  it("each scheme's disclosure month and source; one without a portfolio says so; each common stock with each weight", async () => {
    await page("135106,122639,108467"); await ready();
    const dates = sec().querySelector(".mfo-dates")!;
    expect(dates.textContent).toContain("31 Oct 2026");
    expect(within(dates as HTMLElement).getByRole("link", { name: "SBI Mutual Fund, monthly portfolio disclosure" })).toBeTruthy();
    expect(dates.textContent).toContain("not available");   // the scheme whose portfolio is not stored
    const t = sec().querySelector("table.mfo-common")!;
    const rows = [...t.querySelectorAll("tbody tr")].map((r) => [...r.children].map((c) => c.textContent));
    expect(rows.map((r) => r[0])).toEqual(["HDFC Bank Limited", "ICICI Bank Ltd"]);   // the bond is not a stock; Coal India and Reliance are held by one scheme each
    expect(rows[0].slice(1, 4)).toEqual(["12.90%", "7.49%", "—"]);   // the scheme with no portfolio: unknown, never 0%
  });

  it("uses each scheme's existing public portfolio answer (no new route)", async () => {
    await page("135106,122639");
    expect(api.calls).toEqual(expect.arrayContaining(["/api/mf/135106/portfolio", "/api/mf/122639/portfolio"]));
    expect(api.calls.filter((c) => !/^\/api\/mf(\/compare|\/scores|\/\d+\/(facts|portfolio)|\?)/.test(c))).toEqual([]);
  });
});
