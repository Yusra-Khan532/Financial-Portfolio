// @vitest-environment jsdom
// Task #748 (developer pack of 16 Dec 2026, 01 Your money §1 to §10): the summary bar, the tab row with the portfolio picker and Hide amounts above
// the table, the All table (no score or trend columns; a row opens its tab), the Equity tab (search, four filters, the counter, sortable headers,
// 6 rows + See all), Mutual funds (weekly strip slot, one row per fund, 2nd folio), ETFs ("Followed"), Watchlist, the two signal chips, "Moved most
// today" (2 gains, 2 falls) and the links. Checked against the pack's 01_Dashboard_page_spec.md and 06_acceptance_checklist.md (E11 to E16).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import {
  NO_FILT, biggestMove, classRow, filterEq, moversOf, peerSignal, profitSignal, scoreSpread, sectorsOf, sortEq, strongValue, upDown, withShares, yearReturn,
  type EqRow, type Item,
} from "../../../lib/fdMoney";
import type { DashPick } from "../../../lib/dashPick";
vi.mock("../../../lib/features", async (orig) => ({ ...(await orig<typeof import("../../../lib/features")>()), useFeature: () => true }));
import { EqTab, MoneyBody, MoneyTools, pickHas, pickSel, type MoneyData } from "./Money";

afterEach(cleanup);

type Held = EqRow & { qty: number | null; value: number | null; todayRs: number | null; held: boolean };
const R = (o: Partial<Held> & { sym: string }): Held => ({ qty: null, value: null, todayRs: null, held: true, name: null, ind: null, size: null, price: null, today: null, prism: null, band: null, st: null, lt: null, peer: null, rev: null, prof: null, ...o });
const ROWS: EqRow[] = [
  R({ sym: "APCOTEXIND", name: "Apcotex Industries", ind: "Industrial Products", sec: "Chemicals", price: 522.8, today: 7.51, prism: 82, band: "Strong", val: 70, st: "Uptrend", lt: "Sideways",
    peer: { w: "In line", rank: 52, of: 111 }, prof: { pct: 37.7, text: null }, qty: 100, value: 52280, todayRs: 3651, held: true }),
  R({ sym: "KARURVYSYA", name: "Karur Vysya Bank", ind: "Banks", sec: "Financial Services", price: 348, today: 6.26, prism: 71, band: "Healthy", val: 80, st: "Strong uptrend", lt: "Uptrend",
    peer: { w: "Leader", rank: 1, of: 12 }, prof: { pct: null, text: "Turned profit" }, qty: 200, value: 69600, todayRs: 4100, held: true }),
  R({ sym: "UTLSOLAR", name: "UTL Solar", ind: "Electrical Equipment", sec: "Capital Goods", price: 72.2, today: -8.1, prism: 38, band: "Weak", val: 30, st: "Downtrend", lt: "Strong downtrend",
    peer: { w: "Laggard", rank: 43, of: 51 }, prof: { pct: null, text: "Loss widened" }, qty: 500, value: 36100, todayRs: -3182, held: true }),
  R({ sym: "TCS", name: "Tata Consultancy", ind: "IT - Software", sec: "Information Technology", price: 3400, today: -0.4, prism: null, band: null, peer: null, prof: null, qty: 10, value: 34000, todayRs: -137, held: true }),
];

describe("figures (pack 01)", () => {
  it("§1/§3 up and down counts leave out unchanged and unknown moves; the biggest move is the largest rupee move either way", () => {
    expect(upDown([1.2, -0.3, 0, 0.001, null, -2])).toEqual({ up: 1, dn: 2, n: 5 });
    expect(biggestMove([{ label: "A", rs: 900 }, { label: "B", rs: -1500 }, { label: "C", rs: null }])?.label).toBe("B");
    expect(biggestMove([{ label: "A", rs: null }])).toBeNull();
  });
  it("§4 search reads name, symbol, industry and sector; score, trend, sector and up/down filters combine", () => {
    expect(filterEq(ROWS, { ...NO_FILT, q: "bank" }).map((r) => r.sym)).toEqual(["KARURVYSYA"]);
    expect(filterEq(ROWS, { ...NO_FILT, q: "capital goods" }).map((r) => r.sym)).toEqual(["UTLSOLAR"]);
    expect(filterEq(ROWS, { ...NO_FILT, band: "Not rated" }).map((r) => r.sym)).toEqual(["TCS"]);
    expect(filterEq(ROWS, { ...NO_FILT, trend: "up" }).map((r) => r.sym)).toEqual(["APCOTEXIND", "KARURVYSYA"]);
    expect(filterEq(ROWS, { ...NO_FILT, trend: "up", day: "down" })).toEqual([]);
    expect(filterEq(ROWS, { ...NO_FILT, day: "down" }).map((r) => r.sym)).toEqual(["UTLSOLAR", "TCS"]);
    expect(sectorsOf(ROWS)).toEqual(["Capital Goods", "Chemicals", "Financial Services", "Information Technology"]);
  });
  it("§4 sortable headers; a row without the figure goes last either way", () => {
    expect(sortEq(ROWS, "value", -1).map((r) => r.sym)).toEqual(["KARURVYSYA", "APCOTEXIND", "UTLSOLAR", "TCS"]);
    expect(sortEq(ROWS, "prism", 1).map((r) => r.sym)).toEqual(["UTLSOLAR", "KARURVYSYA", "APCOTEXIND", "TCS"]);
    expect(sortEq(ROWS, "prism", -1).at(-1)!.sym).toBe("TCS");
  });
  it("§7 the score spread; the strip lists Prism and valuation both 65 or more, highest first", () => {
    expect(scoreSpread(ROWS)).toEqual({ Strong: 1, Healthy: 1, Average: 0, Weak: 1, "Not rated": 1 });
    expect(strongValue(ROWS).map((r) => r.sym)).toEqual(["APCOTEXIND", "KARURVYSYA"]);
  });
  it("§8 profit chip uses the dashboard's own rule (Turned profit grew; Loss widened fell); the peer chip counts lead, lag, in line, none", () => {
    expect(profitSignal(ROWS)).toEqual({ grew: 2, fell: 1, reported: 3, waiting: 1 });
    expect(peerSignal(ROWS)).toEqual({ lead: 1, inLine: 1, lag: 1, none: 1, n: 4 });
  });
  it("§9 Moved most today: the 2 biggest gains then the 2 biggest falls; one side short, the other fills in", () => {
    expect(moversOf(ROWS).map((r) => r.sym)).toEqual(["APCOTEXIND", "KARURVYSYA", "TCS", "UTLSOLAR"]);
    const ups = [5, 4, 3, 2, -1].map((t, i) => R({ sym: "S" + i, today: t }));
    expect(moversOf(ups).map((r) => r.sym)).toEqual(["S0", "S1", "S2", "S4"]);
  });
  it("§1 Nifty 50 over one year from the stored closes; null with less than a year", () => {
    expect(yearReturn([{ d: "2025-12-15", c: 100 }, { d: "2025-12-16", c: 101 }, { d: "2026-06-01", c: 120 }, { d: "2026-12-16", c: 110 }])).toBeCloseTo(110 / 101 * 100 - 100, 6);
    expect(yearReturn([{ d: "2026-01-02", c: 100 }, { d: "2026-12-16", c: 110 }])).toBeNull();
    expect(yearReturn(undefined)).toBeNull();
  });
});

const acc = (id: string, name: string, n: number) => ({ id, name, from: "Upstox account", n, noun: n === 1 ? "share" : "shares" });
const PICK = (equity: DashPick["choice"]["equity"] = "all", etf: DashPick["choice"]["etf"] = "all", set = vi.fn()): DashPick => ({
  accounts: { equity: [acc("a", "Portfolio A", 2), acc("b", "Portfolio B", 71)], mf: [acc("m", "My funds", 7)], etf: [acc("e", "My ETFs", 4)] },
  choice: { equity, mf: "all", etf }, param: { equity: "all", mf: "all", etf: "all" }, holdings: [], showing: null, heldIn: {} as DashPick["heldIn"], set,
} as unknown as DashPick);

describe("§2 the portfolio picker", () => {
  it("reads All, one portfolio or Some; a picked portfolio counts its own shares and ETFs, and funds stay under All portfolios", () => {
    expect(pickSel(PICK())).toBe("all");
    expect(pickSel(PICK(["a"]))).toBe("a");
    expect(pickSel(PICK(["a", "b"]))).toBe("many");
    expect(pickHas(PICK(["a"]))).toEqual({ eq: true, mf: false, etf: false });
    expect(pickHas(PICK("all", ["e"]))).toEqual({ eq: false, mf: false, etf: true });
    expect(pickHas(PICK())).toEqual({ eq: true, mf: true, etf: true });
  });
});

const item = (key: string, value: number | null, chg: number | null, y: number | null = null): Item => ({ key, value, chg, w: null, m: null, y });
const sc = { kind: "prism" as const, value: 60, label: "Average", locked: false, why: null };
const D = (o: Partial<MoneyData> = {}): MoneyData => {
  const classes = withShares([
    classRow("eq", ROWS.map((r) => item(r.sym, r.value ?? null, r.today, 17.3)), { score: sc }),
    classRow("mf", [item("1", 300000, -0.17, 9.4), item("2", 100000, 0.2, null)], { score: { kind: "mfs", value: 71, label: "Healthy", locked: false, why: null } }),
    classRow("etf", [item("X", 73480, 0.24, 11)], { score: { kind: "none", value: null, label: null, locked: false, why: "" } }),
  ]);
  return {
    model: "prism", eq: ROWS, wl: [R({ sym: "LOTUSDEV", name: "Sri Lotus Developers", ind: "Realty", today: 2.04, prism: 66, band: "Healthy", held: false })], watch: new Set(["LOTUSDEV", "TCS"]),
    mfRows: [{ code: 1, key: "m1", name: "Alpha Midcap Fund - Direct Plan - Growth", cat: "Mid Cap", folio2: false, value: 300000, chg: -0.17, rs: -511, y1: 9.4, score: 51, locked: false },
      { code: 1, key: "m2", name: "Alpha Midcap Fund - Direct Plan - Growth", cat: "Mid Cap", folio2: true, value: 100000, chg: 0.2, rs: 200, y1: null, score: 51, locked: false }],
    etfRows: [{ sym: "SILVERBEES", name: "Silver ETF", tracks: "Silver", held: true, value: 73480, chg: 0.24, rs: 176, y1: 11, y1Why: null },
      { sym: "GOLDBEES", name: "Gold ETF", tracks: "Gold", held: false, value: null, chg: 0.5, rs: null, y1: 20, y1Why: null }],
    ud: { eq: upDown(ROWS.map((r) => r.today)), mf: upDown([-0.17, 0.2]), etf: upDown([0.24]) }, nifty1y: -0.5, classes, failed: { eq: false, mf: false, etf: false }, missing: null,
    mfHold: [], etfItems: [], periods: undefined, priced: "2026-12-16", navOn: "2026-12-14", quarter: "Sep 2026", loading: false, fundsLoading: false, booksLoading: { mf: false, etf: false },
    counts: { all: 7, eq: 4, mf: 2, etf: 2, watch: 2, etfHeld: 1 }, ...o,
  } as unknown as MoneyData;
};
const draw = (tab: Parameters<typeof MoneyBody>[0]["tab"], extra: Partial<Parameters<typeof MoneyBody>[0]> = {}) => {
  const onTab = vi.fn();
  const u = render(<MemoryRouter><MoneyBody d={D()} tab={tab} onTab={onTab} compact={false} pick={PICK()} {...extra} /></MemoryRouter>);
  return { ...u, onTab };
};

describe("the section on the page", () => {
  it("the head keeps only expand; the summary bar has Value · Today · 1 year · Holdings, held ETFs only (E11)", () => {
    const ex = vi.fn();
    render(<MemoryRouter><MoneyTools onExpand={ex} /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Expand Your money" })); expect(ex).toHaveBeenCalled();
    cleanup();
    const { container } = draw("all");
    const cells = [...container.querySelectorAll(".fd-sumc")].map((c) => c.textContent);
    expect(cells[0]).toMatch(/^Value₹.*All portfolios$/);
    expect(cells[1]).toMatch(/Today.*· 4 up · 3 down/);   // shares 2 up 2 down, funds 1 and 1, the held ETF 1 up
    expect(cells[2]).toMatch(/1 year.*Nifty 50 −0.50%|1 year.*Nifty 50 −0.5%/);
    expect(cells[3]).toBe("Holdings74 shares · 2 funds · 1 ETF");
    expect(container.querySelector(".fd-sumc [data-p1-hide]")).toBeTruthy();
  });
  it("§2 the tabs carry counts, arrow keys move between them, an empty kind is disabled; picker and Hide amounts sit above the table (E12)", () => {
    const { container, onTab } = draw("all", { d: D({ counts: { all: 4, eq: 4, mf: 0, etf: 0, watch: 2, etfHeld: 0 } as MoneyData["counts"] }) });
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["All 4", "Equity 4", "Mutual fundsFunds 0", "ETFs 0", "Watchlist 2"]);
    expect((screen.getByRole("tab", { name: /Mutual funds/ }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowRight" }); expect(onTab).toHaveBeenCalledWith("eq");
    fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowLeft" }); expect(onTab).toHaveBeenCalledWith("watch");
    const row = container.querySelector(".fd-tabrow")!;
    expect(row.querySelector(".fd-pfb")!.textContent).toContain("All portfolios");
    expect(row.querySelector(".p1-eye, .fd-m-eye")).toBeTruthy();
    expect(row.nextElementSibling!.id).toBe("fd-m-panel");
  });
  it("§2 picking a portfolio sets Equity and ETFs to it; All portfolios sets every kind back", () => {
    const set = vi.fn();
    render(<MemoryRouter><MoneyBody d={D()} tab="all" onTab={vi.fn()} compact={false} pick={PICK("all", "all", set)} /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /All portfolios/ }));
    fireEvent.click(screen.getByRole("menuitemradio", { name: /Portfolio B/ }));
    expect(set.mock.calls).toEqual([["equity", ["b"]], ["etf", ["b"]]]);
    fireEvent.click(screen.getByRole("button", { name: /All portfolios/ }));
    expect(screen.getByRole("menuitem", { name: /Manage portfolios/ }).getAttribute("href")).toBe("/my-investments");
  });
  it("§3 the All table: Investments | Value | Today | Up or down today | Biggest move today | 1 year | Share of total, no score or trend; a row opens its tab (E13)", () => {
    const { onTab } = draw("all");
    const t = screen.getByRole("table");
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Investments", "Value and today", "Today", "Up or down today", "Biggest move today", "1 year", "Share of total", "Open"]);
    expect(t.textContent).not.toMatch(/Score|trend/);
    const rows = within(t).getAllByRole("row").slice(1);
    expect(rows.map((r) => r.querySelector("td")!.textContent!.replace(/\d.*$/, ""))).toEqual(["Equity", "Mutual funds", "ETFs", "Total"]);
    expect(rows[0].textContent).toContain("Karur Vysya Bank");   // task #748 (18 Dec, point 3): the biggest move names the company   // the biggest rupee move among the shares
    expect(rows[2].textContent).toContain("1 held · 1 followed");
    fireEvent.click(rows[1]); expect(onTab).toHaveBeenCalledWith("mf");
    fireEvent.keyDown(rows[2], { key: "Enter" }); expect(onTab).toHaveBeenCalledWith("etf");
    expect(t.closest("[data-p1-hide]")).toBeTruthy();
  });
  it("§8 two signal chips; a tap opens the popover with its split, legend and button; Escape closes it (E16)", () => {
    draw("all");
    const chips = screen.getAllByRole("button", { name: /Profit grew at 2 of 3|1 lead their peers, 1 lag/ });
    expect(chips).toHaveLength(2);
    fireEvent.click(chips[0]);
    const pop = document.getElementById(chips[0].getAttribute("aria-controls")!)!;
    expect(pop.hidden).toBe(false);
    expect(pop.textContent).toContain("2 grew"); expect(pop.textContent).toContain("1 fell"); expect(pop.textContent).toContain("1 not reported yet");
    expect(within(pop).getByRole("button", { name: "See the 1 that fell →" })).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" }); expect(pop.hidden).toBe(true);
  });
  it("§9 Moved most today has 4 cards with S and L; Compact leaves it out; §10 the four links", () => {
    const { container } = draw("all");
    expect(container.querySelectorAll(".fd-mvk")).toHaveLength(4);
    // task #660 01-ph4: the code · industry line keeps its cut, so it carries its full words (live 18 Dec: "SUNPHARMA · Pharmaceuticals & Biotechnology" had none)
    for (const k of container.querySelectorAll(".fd-mvk .fd-ki")) expect(k.getAttribute("title")).toBe(k.textContent);
    expect([...container.querySelectorAll(".fd-links a")].map((a) => a.getAttribute("href"))).toEqual(["/my-investments", "/holdings", "/mf-portfolio", "/etf-portfolio"]);
    cleanup();
    draw("all", { compact: true });
    expect(screen.queryByText(/Moved most today/)).toBeNull();
  });
});

describe("§4 the Equity tab (E14)", () => {
  const many = Array.from({ length: 9 }, (_, i) => R({ sym: "S" + i, name: "Co " + i, ind: i % 2 ? "Banks" : "Auto", sec: i % 2 ? "Financial Services" : "Automobile", today: i - 4, value: 1000 * (i + 1), qty: i + 1, prism: 50 + i, band: "Average" }));
  it("search filters as you type and the focus stays in the box; the counter says 'n of N' with Clear", () => {
    render(<MemoryRouter><EqTab d={D({ eq: many })} onAll={vi.fn()} /></MemoryRouter>);
    const box = screen.getByPlaceholderText("Search name, symbol or industry");
    box.focus(); fireEvent.change(box, { target: { value: "bank" } });
    expect(document.activeElement).toBe(box);
    expect(screen.getByText("of 9", { exact: false }).textContent).toMatch(/^4 of 9/);
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByText("9 shares")).toBeTruthy();
  });
  it("score, trend, sector and up/down filters are there; Down today combines with a sector", () => {
    render(<MemoryRouter><EqTab d={D({ eq: many })} onAll={vi.fn()} /></MemoryRouter>);
    for (const l of ["Fundamental score", "Short-term trend", "Sector"]) expect(screen.getByRole("combobox", { name: l })).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox", { name: "Sector" }), { target: { value: "Automobile" } });
    fireEvent.click(screen.getByRole("button", { name: "Down today" }));
    expect(screen.getByText("of 9", { exact: false }).textContent).toMatch(/^2 of 9/);   // S0 and S2 fell; S4 is unchanged
  });
  it("Stock | Qty | Value | Today | Fundamental score | Short-term | Long-term; headers sort with aria-sort; 6 rows, then See all and Open Equity portfolio", () => {
    const onAll = vi.fn();
    render(<MemoryRouter><EqTab d={D({ eq: many })} onAll={onAll} /></MemoryRouter>);
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent!.replace(/[↕▲▼]/g, ""))).toEqual(["Stock", "Qty", "Value", "Today", "Fundamental score", "Short-term", "Long-term"]);
    expect(screen.getAllByRole("row")).toHaveLength(1 + 6);
    const first = () => within(screen.getAllByRole("row")[1]).getAllByRole("link")[0].textContent;
    expect(first()).toBe("Co 8");   // value, highest first (task #748, 18 Dec: the name leads, S8 on the small line)
    const today = screen.getByRole("button", { name: /^Today/ });
    fireEvent.click(today); expect(today.closest("th")!.getAttribute("aria-sort")).toBe("descending"); expect(first()).toBe("Co 8");
    fireEvent.click(today); expect(today.closest("th")!.getAttribute("aria-sort")).toBe("ascending"); expect(first()).toBe("Co 0");
    fireEvent.click(screen.getByRole("button", { name: "See all 9 shares" })); expect(onAll).toHaveBeenCalled();
    expect(screen.getByRole("link", { name: "Open Equity portfolio →" }).getAttribute("href")).toBe("/holdings");
  });
  it("the expanded table shows every row; a BSE code shows the company name (U-08)", () => {
    render(<MemoryRouter><EqTab d={D({ eq: [...many, R({ sym: "526443", name: "Example Industries", value: 1 })] })} full /></MemoryRouter>);
    expect(screen.getAllByRole("row")).toHaveLength(1 + 10);
    expect(screen.getByRole("link", { name: "Example Industries" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "526443" })).toBeNull();
  });
});

describe("§5 to §7 the other tabs (E15)", () => {
  it("Mutual funds: the weekly strip first, then one row per fund, a second folio says so, the score pill and the NAV date", () => {
    const { container } = draw("mf", { strip: <div data-testid="strip">This week</div> });
    expect(container.querySelector("#fd-m-panel")!.firstElementChild!.getAttribute("data-testid")).toBe("strip");
    const t = screen.getByRole("table", { name: "Your mutual funds" });
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Fund", "Value", "Today", "1 year", "Share", "Mutual Fund Score"]);
    expect(within(t).getAllByRole("link", { name: "Alpha Midcap" })).toHaveLength(2);
    expect(t.textContent).toContain("Mid Cap · 2nd folio");
    expect(t.textContent).toContain("New");
    expect(screen.getByText(/these are of 14 Dec/)).toBeTruthy();
  });
  it("ETFs: ETF | Tracks | Value | Today | 1 year | Share; a followed ETF says Followed and has no share", () => {
    draw("etf");
    const t = screen.getByRole("table", { name: "Your ETFs" });
    expect(within(t).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["ETF", "Tracks", "Value", "Today", "1 year", "Share"]);
    const gold = within(t).getAllByRole("row")[2];
    expect(gold.textContent).toContain("Followed"); expect(gold.textContent).toContain("−");
  });
  it("Watchlist: search, My watchlist / With holdings, + Add a stock, the score spread, the Held tag and the peer label (i)", () => {
    const { container } = draw("watch");
    expect(screen.getByPlaceholderText("Search 2 stocks you follow")).toBeTruthy();
    expect(screen.getByRole("button", { name: /My watchlist.*· 2/ }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: /With holdings · 5/ }));
    expect(screen.getByPlaceholderText("Search 5 stocks you follow")).toBeTruthy();
    expect(screen.getByRole("link", { name: /\+ Add/ }).getAttribute("href")).toBe("/watchlist");
    expect(container.querySelector(".fd-spread")!.textContent).toContain("Fundamental score of 5 stocks");
    expect(screen.getAllByText("Held").length).toBe(4);
    expect(screen.getByRole("columnheader", { name: /Peer label/ })).toBeTruthy();
    expect(screen.getByText("Strong on fundamentals and value", { exact: false })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open in screener →" }).getAttribute("href")).toBe("/screener");
    expect(container.querySelector(".fd-sigline")).toBeNull();   // the chips and movers belong to the holdings tabs
  });
});
