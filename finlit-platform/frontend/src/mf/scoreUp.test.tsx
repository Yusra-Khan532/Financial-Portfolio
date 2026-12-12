// @vitest-environment jsdom
// Mutual Fund Score upgrades in a DOM: history chart, breakdown + radar, screener (filters, URL state, CSV columns, locked page, no request below Gold),
// leaderboard, compare, chip, admin panel and the wording scan.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const st = vi.hoisted(() => ({ plan: "gold" as "basic" | "silver" | "gold", calls: [] as string[], routes: {} as Record<string, unknown> }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (path: string) => { st.calls.push(path); const k = Object.keys(st.routes).find((r) => path.startsWith(r)); if (!k) throw new Error("no route " + path); return st.routes[k]; }),
  apiSend: vi.fn(async () => ({})),
}));
vi.mock("../lib/ui", () => ({
  useUI: () => ({ has: (t: string) => ({ basic: 0, silver: 1, gold: 2, mfetf: 1, equity: 1, combined: 1, platinum: 2 })[st.plan] >= ({ basic: 0, silver: 1, gold: 2, mfetf: 1, equity: 1, combined: 1, platinum: 2 } as Record<string, number>)[t], upgrade: vi.fn(), toast: vi.fn() }),
  TIER: { gold: { n: "Gold", tc: "--gold", ic: "star" }, silver: { n: "Silver", tc: "--silver", ic: "star" } },
}));
import { HistoryChart, ScoreHistoryCard } from "./ScoreHistory";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { ScoreCompare } from "./ScoreCompare";
import { ScoreChip } from "./ScoreCell";
import { FundScoreCard } from "./ScoreCard";
import { ScoreAdminPanel } from "./ScoreAdminPanel";
import { FundScoreScreenerPage } from "../pages/FundScoreScreener";
import { LEVEL_TOLERANCE, VIEWS, chips, clearChip, compareTo, csvUrl, emptyQuery, paramsToQuery, queryToParams, serverParams, CSV_HEADS } from "../lib/mfScoreUp";
import { MF_SCORE_COMPLIANCE, MF_SCORE_NAME } from "../lib/mfScore";

const BANNED = /\b(buy|sell|hold|recommended|best[- ]to[- ]buy|top pick|winner|avoid)\b/i;
const wd = (v: number) => (v >= 70 ? "Strong" : v >= 50 ? "Fair" : "Weak");
const pill = (p: number, r: number, c: number, q: number) => ({ performance: wd(p), risk: wd(r), cost: wd(c), quality: wd(q) });
const pt = (d: string, f: number) => ({ date: d, week: d, final: f, label: f >= 65 ? "Healthy" : "Average", status: "RATED", pillars: pill(f, f - 5, f + 5, f), rank: 5, rankOf: 40, percentile: 80 });
const item = (n: number, o: Record<string, unknown> = {}) => ({ key: "mf:" + n, kind: "mf", code: n, symbol: null, name: `Fund ${n}`, amc: "Test Mutual Fund", plan: "Direct", group: "EQ-LARGE", sub: "large-cap", categoryLabel: "Large Cap",
  final: 80 - n, label: "Healthy", status: "RATED", reason: null, pillars: pill(70, 60, 50, 40), rank: n, rankOf: 40, aumCr: 1234, ageYears: 8.2, ter: 0.55, r1y: 12.3, r3y: 15.1, r5y: null, fullData: true, flags: [], ...o });
const wrap = (ui: React.ReactNode, at = "/fund-score-screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } }); const Where = () => <output data-testid="loc">{useLocation().search}</output>;
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="*" element={<>{ui}<Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
beforeEach(() => { st.plan = "gold"; st.calls = []; st.routes = {}; });
afterEach(cleanup);

describe("pure helpers", () => {
  it("states the ahead / level / behind tolerance", () => {
    expect(LEVEL_TOLERANCE).toBe(3);
    expect([compareTo(70, 60), compareTo(62, 60), compareTo(50, 60), compareTo(null, 60)]).toEqual(["ahead", "level", "behind", "na"]);
  });
  it("round-trips the screener state through the address", () => {
    const q = { ...emptyQuery(), plan: "all", subs: ["large-cap"], labels: ["Strong"], min: "60", cost: ["70", ""] as [string, string], full: true, sort: "ter", dir: "asc" as const, page: 3 };
    const back = paramsToQuery(queryToParams(q));
    expect(back).toMatchObject({ plan: "all", subs: ["large-cap"], labels: ["Strong"], min: "60", full: true, sort: "ter", dir: "asc", page: 3 });
    expect(back.cost).toEqual(["70", ""]);
    expect(queryToParams(emptyQuery()).toString()).toBe("");
    // task #369: no plan is preselected: every plan is asked for and no chip shows; a chosen plan is a chip that clears back to every plan
    expect(paramsToQuery(new URLSearchParams("")).plan).toBe("all"); expect(serverParams(emptyQuery(), null).get("plan")).toBe("all"); expect(chips(emptyQuery())).toEqual([]);
    expect(chips({ ...emptyQuery(), plan: "Direct" }).map((c) => c.text)).toEqual(["Direct plan"]); expect(clearChip({ ...emptyQuery(), plan: "Direct" }, "plan").plan).toBe("all");
    expect(queryToParams({ ...emptyQuery(), plan: "Direct" }).toString()).toBe("plan=Direct");
    const sp = serverParams(q, { limit: 50, offset: 100 });
    expect(sp.get("cost_min")).toBe("70");
    expect(sp.get("offset")).toBe("100");
    expect(sp.get("plan")).toBe("all");
    expect(csvUrl(q)).toContain("format=csv");
    expect(csvUrl(q)).toContain("limit=6000");
  });
  it("shows and clears active filter chips", () => {
    const q = { ...emptyQuery(), min: "60", labels: ["Strong", "Healthy"], terMax: "1" };
    expect(chips(q).map((c) => c.text)).toEqual(["Strong, Healthy", "Score 60 to ∞", "Expense ratio up to 1%"]);
    expect(clearChip(q, "labels").labels).toEqual([]);
  });
  it("names the quick views neutrally and uses only the four parts", () => {
    for (const v of VIEWS) { expect(v.label + v.say).not.toMatch(BANNED); expect(Object.keys(v.set).every((k) => ["min", "perf", "risk", "cost", "quality"].includes(k))).toBe(true); }
  });
  it("lists the CSV columns the server sends", () => { expect(CSV_HEADS.slice(0, 6)).toEqual(["Fund", "Fund house", "Plan", "Category", "Score", "Label"]); expect(CSV_HEADS).toHaveLength(19); });
});

describe("score history", () => {
  it("draws the line, the zones and a tooltip", () => {
    const { container } = render(<HistoryChart points={[pt("2026-09-25", 61), pt("2026-10-02", 63), pt("2026-10-23", 68)]} />);
    expect(container.querySelectorAll("rect").length).toBe(5);
    expect(container.querySelectorAll("path").length).toBe(1);
    fireEvent.click(screen.getByLabelText("Risk"));
    expect(container.querySelectorAll("path").length).toBe(2);
    fireEvent.pointerMove(container.querySelector("svg")!, { clientX: 5 });
    expect(screen.getByRole("status").textContent).toMatch(/Score 61\.0/);
  });
  it("says why there is no chart yet", async () => {
    st.routes["/api/mf/5/score/history"] = { locked: false, points: [pt("2026-10-23", 68)], count: 1, firstDate: "2026-10-23", note: "Not enough history yet: the score is stored weekly from 23 Oct 2026.", changes: null };
    wrap(<ScoreHistoryCard code={5} />);
    expect((await screen.findByText(/Not enough history yet/)).textContent).toMatch(/Not enough history yet: the score is stored weekly from 23 Oct 2026/);
  });
  it("shows the stored change sentence", async () => {
    st.routes["/api/mf/5/score/history"] = { locked: false, points: [pt("2026-09-25", 61), pt("2026-10-23", 68)], count: 2, firstDate: "2026-09-25", note: null, changes: { text: "The score moved up 7 points, from 61.0 to 68.0, since 25 Sep 2026." } };
    wrap(<ScoreHistoryCard code={5} />);
    expect((await screen.findByTestId("score-change")).textContent).toMatch(/moved up 7 points/);
  });
  it("draws nothing for a locked answer", async () => {
    st.routes["/api/mf/5/score/history"] = { locked: true, points: [], count: null, firstDate: null, note: null, changes: null };
    const { container } = wrap(<ScoreHistoryCard code={5} />);
    await vi.waitFor(() => expect(container.querySelector("[aria-busy]")).toBeNull());
    expect(container.querySelector(".mfu")).toBeNull();
  });
});

describe("breakdown", () => {
  const m = (id: string, pillar: string, state: string, own: number | null, points: number | null, extra = {}) => ({ id, label: id.toLowerCase(), pillar, state, value: own, own, peer: 5, peerN: 30, points, weight: 8, groupValue: null, why: null, ...extra });
  const s = { locked: false, group: "EQ-LARGE", groupName: "Large", status: "RATED", final: 66, label: "Healthy", disclaimer: "", method: "", model: "", months: 74, peers: { kind: "grp", n: 31, text: "" },
    pillars: [{ key: "performance", name: "Performance", reading: "Strong" }, { key: "risk", name: "Risk", reading: "Fair" }, { key: "cost", name: "Cost", reading: "Fair" }, { key: "quality", name: "Quality", reading: "Weak" }],
    metrics: [m("A_ONE", "performance", "A", 12, 90), m("F_TWO", "cost", "F", null, 35, { whyText: "expense ratio not reported", why: "ter_missing" }), m("N_THREE", "quality", "N", null, null)],
    categoryMedian: { performance: "Fair", risk: "Fair", cost: "Fair", quality: "Fair", final: 52, n: 40, plan: "Direct", categoryLabel: "Large Cap" } } as never;
  it("shows the four parts against the category median as a table (task #132: no radar), the data gaps box and the measure table", () => {
    render(<ScoreBreakdown s={s} />);
    expect(screen.queryByRole("img")).toBeNull();
    const parts = screen.getAllByRole("table")[0];
    expect(within(parts).getByRole("columnheader", { name: "Category median (40 funds)" })).toBeTruthy();
    expect([...parts.querySelectorAll("tbody tr")].map((r) => [...r.children].map((c) => c.textContent))).toEqual([["Performance", "Strong", "Fair"], ["Risk", "Fair", "Fair"], ["Cost", "Fair", "Fair"], ["Quality", "Weak", "Fair"]]);
    const gaps = screen.getByLabelText("Data gaps");
    expect(gaps.textContent).toMatch(/1 measure\(s\) used the group value/); expect(gaps.textContent).toMatch(/expense ratio not reported/);
    fireEvent.click(screen.getByText("Show the measure-by-measure table"));
    const t = screen.getAllByRole("table")[1];
    expect(within(t).getAllByText("Filled").length).toBe(1); expect(within(t).getByText(/does not apply to this kind of fund/)).toBeTruthy();
    expect(within(t).getAllByRole("row").length).toBe(1 + 4 + 3);
  });
  it("draws nothing for an unrated fund", () => { const { container } = render(<ScoreBreakdown s={{ ...(s as object), final: null } as never} />); expect(container.innerHTML).toBe(""); });
});

describe("screener", () => {
  it("shows the upgrade page and makes no request below Gold", () => {
    for (const plan of ["basic", "silver"] as const) {
      st.plan = plan; st.calls = [];
      wrap(<FundScoreScreenerPage />);
      expect(screen.getByRole("heading", { level: 1, name: "Mutual Fund Score screener" })).toBeTruthy();
      expect(st.calls).toEqual([]);
      cleanup();
    }
  });
  const setup = () => { st.routes["/api/mf/score-screener/facets"] = { locked: false, categories: [{ sub: "large-cap", label: "Large Cap", group: "EQ-LARGE", n: { Direct: 40, Regular: 40 } }], runDate: "2026-10-23" };
    st.routes["/api/mf/score-screener?"] = { locked: false, total: 120, runDate: "2026-10-23", items: [item(1), item(2), item(3, { final: null, label: null, ter: null })] }; };
  // Task #656 (12 Dec 2026, "Filters on top, presets reworked"): the left panel ("Score & analytics filters", typed as a draft and applied with Apply filters)
  // became the shared filter bar: the score range in the filter row (applied when its box is left or Enter is pressed), and each of the four parts in More
  // filters as Any · Weak · Fair · Strong (bands only, as the server allows). Reset still clears them.
  it("task #656: the score range is in the filter row and the four parts in More filters; Reset clears them", async () => {
    setup(); wrap(<FundScoreScreenerPage />, "/fund-score-screener?perf_min=70");
    await screen.findByText("Fund 1");
    expect(document.querySelector("[data-fgx=score]")).toBeNull();                          // no side panel
    const bar = screen.getByRole("region", { name: "Filters" });
    fireEvent.click(within(bar).getByRole("button", { name: /^Score range/ }));
    const range = screen.getByRole("group", { name: "Score range" });
    fireEvent.change(within(range).getByLabelText("Mutual Fund Score, at least"), { target: { value: "60" } });
    fireEvent.keyDown(within(range).getByLabelText("Mutual Fund Score, at least"), { key: "Enter" });
    expect(screen.getByTestId("loc").textContent).toMatch(/min=60/);
    const more = within(bar).getByRole("button", { name: /More filters/ });
    expect(more.textContent).toMatch(/1/);                                                   // the Performance part from the address
    if (more.getAttribute("aria-expanded") !== "true") fireEvent.click(more);
    const parts = screen.getByRole("group", { name: "More filters" });
    for (const g of ["Performance", "Risk", "Cost", "Quality"]) expect(within(parts).getByRole("group", { name: g })).toBeTruthy();
    expect(within(within(parts).getByRole("group", { name: "Performance" })).getByRole("button", { name: "Strong" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(within(parts).getByRole("group", { name: "Quality" })).getByRole("button", { name: "Fair" }));
    expect(screen.getByTestId("loc").textContent).toMatch(/perf_min=70/); expect(screen.getByTestId("loc").textContent).toMatch(/quality_min=50&quality_max=69.9/);
    fireEvent.click(within(bar).getByRole("button", { name: "Reset" }));
    expect(screen.getByTestId("loc").textContent).toBe("");
  });
  it("task #542 (items 13, 58, 138): the date the scores were worked out reads 23 Oct 2026 in all three places, never 2026-10-23", async () => {
    setup(); wrap(<FundScoreScreenerPage />);
    await screen.findByText("Fund 1");
    // task #656: the line above the table moved into the header's data status chip ("Scores of 23 Oct 2026 · NAVs of …"), as the layout's header card asks
    expect(document.querySelector(".fb-chip")!.textContent).toMatch(/^Scores of 23 Oct 2026/);
    expect(document.body.textContent).toContain("23 Oct 2026");
    expect(document.body.textContent).not.toMatch(/\b20\d\d-\d\d-\d\d\b/);
  });
  it("lists funds, filters through the address, pages, and offers CSV and compare", async () => {
    setup(); wrap(<FundScoreScreenerPage />);
    expect(await screen.findByText("Fund 1")).toBeTruthy();
    expect(document.querySelector(".fb-count")!.textContent).toBe("120 funds match");           // task #656: the match count with the applied filters
    expect(st.calls.some((c) => c.startsWith("/api/mf/score-screener?") && c.includes("plan=all") && c.includes("limit=50"))).toBe(true);
    const bar = screen.getByRole("region", { name: "Filters" });
    fireEvent.click(within(bar).getByRole("button", { name: /^Score label/ }));
    fireEvent.click(within(screen.getAllByRole("group", { name: "Score label" })[0]).getByLabelText("Strong"));
    expect(screen.getByTestId("loc").textContent).toContain("labels=Strong");
    expect(within(bar).getByRole("button", { name: "Remove Label: Strong" })).toBeTruthy();
    // task #656: a preset keeps the other filters (it was a fresh screen that dropped all but the plan)
    fireEvent.click(within(bar).getByRole("button", { name: "High Risk part" }));
    expect(screen.getByTestId("loc").textContent).toContain("risk_min=70"); expect(screen.getByTestId("loc").textContent).toContain("labels=Strong");
    expect(within(bar).getByRole("button", { name: "High Risk part" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByTestId("loc").textContent).toContain("page=2");
    fireEvent.click(within(bar).getByRole("button", { name: "Reset" }));
    expect(screen.getByTestId("loc").textContent).toBe("");
    expect(screen.getByRole("button", { name: /Download CSV/ })).toBeTruthy();
    const compare = screen.getByRole("button", { name: /Compare/ }) as HTMLButtonElement;
    expect(compare.disabled).toBe(true);
    fireEvent.click(screen.getByLabelText(/^Compare Fund 1, /)); fireEvent.click(screen.getByLabelText(/^Compare Fund 2, /));   // task #624 (MF-28): the plan is named
    expect(compare.disabled).toBe(false);
  });
  // Task #656: the side panel's groups (collapse, "1 active" badges) became the bar; an address from before still opens the same screen, each filter a pill,
  // the More filters count says how many of its filters are on, and every control writes the same address keys as before.
  it("an address from before opens the same filters on the bar, each as a pill, with the same address keys", async () => {
    setup(); wrap(<FundScoreScreenerPage />, "/fund-score-screener?labels=Strong&cost_min=70&plan=Regular&sub=large-cap&full=1");
    await screen.findByText("Fund 1");
    const bar = screen.getByRole("region", { name: "Filters" });
    const pills = within(bar).getAllByRole("button", { name: /^Remove / }).map((b) => b.getAttribute("aria-label"));
    expect(pills).toEqual(["Remove Label: Strong", "Remove Large Cap", "Remove Plan: Regular", "Remove Cost: Strong", "Remove Full data only"]);
    expect(within(bar).getByRole("button", { name: /More filters/ }).textContent).toMatch(/2/);    // Cost and Only funds with full data
    expect(within(within(bar).getByRole("group", { name: "Plan" })).getByRole("button", { name: "Regular" }).getAttribute("aria-pressed")).toBe("true");
    const more = within(bar).getByRole("button", { name: /More filters/ });
    if (more.getAttribute("aria-expanded") !== "true") fireEvent.click(more);
    const panel = screen.getByRole("group", { name: "More filters" });
    fireEvent.click(within(within(panel).getByRole("group", { name: "Risk" })).getByRole("button", { name: "Strong" }));
    const loc = screen.getByTestId("loc").textContent!;
    expect(loc).toContain("risk_min=70"); expect(loc).toContain("cost_min=70"); expect(loc).toContain("plan=Regular"); expect(loc).toContain("sub=large-cap"); expect(loc).toContain("full=1"); expect(loc).toContain("labels=Strong");
    fireEvent.click(within(within(panel).getByRole("group", { name: "Risk" })).getByRole("button", { name: "Any" }));
    expect(screen.getByTestId("loc").textContent).not.toContain("risk_min");
    fireEvent.click(within(panel).getByLabelText("Only funds with full data"));
    expect(screen.getByTestId("loc").textContent).not.toContain("full=1");
    fireEvent.click(within(bar).getByRole("button", { name: "Remove Large Cap" }));
    expect(screen.getByTestId("loc").textContent).not.toContain("sub=");
  });
  // Task #542, item 37 (M37, 5 Dec 2026): "The fund house sits in a narrow column beside each name ("Aditya Birla Sun Life" wraps over three lines). Put it
  // under the fund name in small text." The fund list's flex row on .mf-table th.mf-name (mf.css) reached this table and laid the house beside the name.
  it("task #542 item 37: the fund house is under the fund name in small text, not in a column beside it", async () => {
    setup(); wrap(<FundScoreScreenerPage />);
    const name = (await screen.findByText("Fund 1")).closest("th.mf-name")!;
    expect([...name.children].map((e) => e.tagName + ":" + e.textContent)).toEqual(["A:Fund 1", "SMALL:Test · Direct"]);   // " Mutual Fund" is dropped; task #624 (MF-28): the plan beside it
    const css = readFileSync(resolve(process.cwd(), "src/styles/fgx.css"), "utf8");
    expect(css).toMatch(/\.mf-table\.mfu-table tbody th\.mf-name \{ display: table-cell;/);                       // outranks mf.css's flex row (loaded after fgx.css)
    expect(css).toMatch(/\.mfu-table \.mf-name small \{ display: block; margin-top: 2px; font-size: var\(--fs-12\);[^}]*color: var\(--muted\); \}/);
    expect(readFileSync(resolve(process.cwd(), "src/styles/mf.css"), "utf8")).toMatch(/\.mf-table tbody th\.mf-name \{ display: flex;/);  // the rule it overrides
  });
  it("sorts by a column, showing missing values as dashes", async () => {
    setup(); wrap(<FundScoreScreenerPage />);
    await screen.findByText("Fund 1");
    fireEvent.click(screen.getByRole("button", { name: /Expense %/ }));
    expect(screen.getByTestId("loc").textContent).toMatch(/sort=ter&dir=desc/);
    const row = screen.getByText("Fund 3").closest("tr")!;
    expect(within(row).getAllByText("—").length).toBe(3);
  });
  it("opens the leaderboard with the median, the spread and the near-identical note", async () => {
    setup();
    st.routes["/api/mf/leaderboard"] = { locked: false, sub: "large-cap", plan: "Direct", categoryLabel: "Large Cap", items: [item(1), item(2)], stats: { median: 70, p25: 65, p75: 74, min: 60, max: 79, n: 2, notRated: 3, performance: 60, risk: 60, cost: 60, quality: 60 }, nearIdentical: true, nearIdenticalText: "Funds in this category are near-identical: cost carries the most weight." };
    wrap(<FundScoreScreenerPage />, "/fund-score-screener?tab=board&sub=large-cap");
    expect((await screen.findByTestId("board-stats")).textContent).toMatch(/Median score 70\.0.*65\.0 and 74\.0/);
    expect(screen.getByText(/near-identical/)).toBeTruthy();
    expect(screen.getByLabelText("Ranks 1 of 2 on this score")).toBeTruthy();
    expect(document.body.textContent).toMatch(/ranks higher on this score/);
  });
});

describe("compare, chip, admin", () => {
  it("shows ahead, level and behind with the tolerance, the radar, rings and the ETF vs index link", async () => {
    const mk = (code: number, f: number, p: number, group = "EQ-LARGE") => ({ code, symbol: null, plan: "Direct", group, final: f, label: "Healthy", status: "RATED", reason: null, pillars: pill(p, 60, 60, 60), rank: 1, rankOf: 9, flags: [], confidence: 1, category: "x" });
    st.routes["/api/mf/scores?"] = { locked: false, total: 2, items: [mk(1, 70, 70, "OT-PASSIVE"), mk(2, 80, 71), mk(3, 60, 60)] };
    st.routes["/api/mf/scores/history"] = { locked: false, series: { "mf:1": [{ date: "2026-09-25", final: 60, label: "Average" }, { date: "2026-10-23", final: 70, label: "Healthy" }], "mf:2": [], "mf:3": [] } };
    wrap(<ScoreCompare codes={[1, 2, 3]} names={["A", "B", "C"]} />);
    expect(await screen.findByText(/total score is level within 3 points/)).toBeTruthy();
    await screen.findAllByText("ahead");
    const perf = screen.getByRole("rowheader", { name: "Performance" }).closest("tr")!;
    expect(within(perf).getByText("level")).toBeTruthy(); expect(within(perf).getByText("behind")).toBeTruthy();
    expect(within(screen.getByText("Score (0 to 100)").closest("tr")!).getByText("ahead")).toBeTruthy();
    expect(screen.getByRole("img", { name: /The four parts of each fund/ })).toBeTruthy();
    expect(screen.getByRole("img", { name: /Score over time/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: "ETF vs index fund" })).toBeTruthy();
  });
  it("locks compare below Gold and asks nothing for history", () => {
    st.plan = "silver"; st.routes["/api/mf/scores?"] = { locked: true, items: [] };
    wrap(<ScoreCompare codes={[1, 2]} />);
    expect(st.calls.some((c) => c.includes("history"))).toBe(false);
    expect(screen.getAllByText("Locked: Gold plan").length).toBeGreaterThan(3);
  });
  it("draws the score chip only with a score", () => {
    const { container, rerender } = render(<ScoreChip item={{ final: 71.4, label: "Healthy", status: "RATED" }} />);
    expect(container.textContent).toContain("71"); expect(container.querySelector(".b-hi")).toBeTruthy();
    rerender(<ScoreChip item={{ final: null, label: null, status: "NOT RATED" }} />); expect(container.innerHTML).toBe("");
    rerender(<ScoreChip />); expect(container.innerHTML).toBe("");
  });
  it("shows the admin health view marked internal", async () => {
    st.routes["/api/admin/mf-score/health"] = { internal: true, lastRun: { at: "2026-10-23T02:00:00", status: "ok", written: 5120, seconds: 9.1 }, total: 5120, status: { RATED: 4000, "NOT RATED": 120 },
      distribution: { bins: [], byGroup: { "EQ-LARGE": [0, 1, 2, 3, 4, 5, 4, 3, 2, 1] } }, filled: [{ group: "EQ-LARGE", funds: 90, withAGap: 12, measuresFilled: 15 }], zeroCounters: { ter_zero: 3 },
      notRated: [{ reason: "Under 12 months of NAV history", n: 120 }], topMissing: [{ id: "TER_ABS", label: "Expense ratio", why: "ter_missing", whyText: "expense ratio not reported", n: 40 }], peerSizes: { buckets: ["0 to 7"], byKind: { sub: [3] } }, history: { rows: 9, first: "2026-10-19", last: "2026-10-19" } };
    st.routes["/api/admin/mf-score/calibration"] = { internal: true, label: "Internal, descriptive, not a forecast. Do not publish.", monthsAgo: 12, asOf: "", historyStarts: null, funds: 0, quintiles: [], note: "The stored score history is too short for this look back: no weekly rows are stored yet.", how: "x" };
    wrap(<ScoreAdminPanel />);
    expect(await screen.findByText(/5,120 funds stored/)).toBeTruthy();
    expect(screen.getByText(/expense ratio not reported/)).toBeTruthy(); expect(screen.getByText(/ter_zero: 3/)).toBeTruthy();
    expect(await screen.findByText(/Internal, descriptive, not a forecast/)).toBeTruthy(); expect(await screen.findByText(/too short for this look back/)).toBeTruthy();
  });
});

describe("wording", () => {
  it("has no advice words in the new components", () => {
    for (const f of ["ScoreHistory.tsx", "ScoreBreakdown.tsx", "ScoreCompare.tsx", "ScoreAlertButton.tsx", "ScoreAdminPanel.tsx", "Radar.tsx", "../pages/FundScoreScreener.tsx", "../lib/mfScoreUp.ts"]) {
      const src = readFileSync(resolve(__dirname, f), "utf8");
      const strings = (src.match(/"[^"\n]{8,}"|`[^`\n]{8,}`/g) || []).filter((x) => !/className|^["`](\.\.|\/|@)/.test(x));
      for (const x of strings) expect(x.replace(/not a recommendation|not investment advice/gi, ""), f).not.toMatch(BANNED);
    }
    expect(MF_SCORE_COMPLIANCE).toContain("not a recommendation");
  });
});


describe("exchange-traded funds get no Mutual Fund Score", () => {
  it("the card disappears when the server says the score is not offered (an ETF-category scheme opened as a fund)", async () => {
    st.routes = { "/api/mf/45678/score": { locked: false, notOffered: true, final: null, status: "NOT SCORED", reason: "Mutual Fund Score is not given for exchange-traded funds.", pillars: [], reasons: {}, metrics: [] } };
    wrap(<FundScoreCard code={45678} />, "/funds/45678");
    await waitFor(() => expect(screen.queryByLabelText(MF_SCORE_NAME)).toBeNull());
    expect(st.calls.some((c) => c.startsWith("/api/mf/45678/score"))).toBe(true);
  });
  it("the Fund Score Screener no longer offers an ETF plan", () => {
    st.routes = { "/api/mf/score-screener": { locked: false, total: 0, items: [], runDate: null } };
    wrap(<FundScoreScreenerPage />);
    expect(screen.queryByRole("button", { name: /^ETF$/ })).toBeNull();
  });
});

describe("part words", () => {
  it("compares the four parts as words", async () => {
    const { compareWords } = await import("../lib/mfScoreUp");
    expect([compareWords("Strong", "Fair"), compareWords("Fair", "Fair"), compareWords("Weak", "Fair"), compareWords(null, "Fair"), compareWords("Not scored", "Fair")]).toEqual(["ahead", "level", "behind", "na", "na"]);
  });
});

describe("task #403: each part of the score card says what higher means", () => {
  it("a rated fund's card shows a 'Higher is better' line on each of its four parts, always visible (not only a tooltip), and no combined note", async () => {
    st.routes = { "/api/mf/45678/score": { locked: false, group: "EQ-FLEXI", groupName: "Flexi Cap", status: "RATED", final: 59, label: "Average", disclaimer: "", method: "", model: "", months: 74,
      peers: { kind: "grp", n: 36, text: "" }, rank: 14, rankOf: 36,
      pillars: [{ key: "performance", name: "Performance", reading: "Weak", points: 40.3 }, { key: "risk", name: "Risk", reading: "Strong", points: 86.5 },
        { key: "cost", name: "Cost", reading: "Strong", points: 71.5 }, { key: "quality", name: "Quality", reading: "Weak", points: 41 }],
      reasons: { strengths: [], watchouts: [], gaps: [], notApplicable: [], substitutions: [] }, metrics: [], flags: [] } };
    wrap(<FundScoreCard code={45678} />, "/funds/45678");
    const lines = await screen.findAllByTestId("part-line");
    expect(lines.map((l) => [l.closest("li")!.querySelector(".mfs-pn")!.textContent, l.textContent])).toEqual([
      ["Performance", "Higher is better: did better than similar funds"],
      ["Risk", "Higher is better: a calmer ride, smaller falls"],
      ["Cost", "Higher is better: lower costs"],
      ["Quality", "Higher is better: proven, large enough, soundly built"],
    ]);
    for (const l of lines) { expect(l.closest("ul")!.className).toBe("mfs-pillars"); expect(l.textContent).not.toMatch(BANNED); }
    expect(screen.queryByText(/High and low:/)).toBeNull();
  });
});
